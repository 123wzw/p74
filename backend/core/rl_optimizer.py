"""
Reinforcement Learning Optimizer for Genetic Circuit Parameters
Uses PPO (Proximal Policy Optimization) to optimize promoter strength,
RBS translation efficiency, and other circuit parameters to achieve
target protein expression levels.
"""

import numpy as np
from typing import Dict, List, Optional, Tuple, Callable
from dataclasses import dataclass, field
from scipy.integrate import odeint
import json


@dataclass
class ParameterBounds:
    name: str
    lower: float
    upper: float
    initial_value: Optional[float] = None
    log_scale: bool = False


@dataclass
class OptimizationConfig:
    target_species: str
    target_value: float
    tolerance: float = 0.05
    max_episodes: int = 500
    max_steps_per_episode: int = 50
    learning_rate: float = 3e-4
    gamma: float = 0.99
    gae_lambda: float = 0.95
    clip_epsilon: float = 0.2
    entropy_coefficient: float = 0.01
    value_coefficient: float = 0.5
    batch_size: int = 64
    hidden_size: int = 128
    num_layers: int = 2
    simulation_t_end: float = 100.0
    simulation_t_points: int = 500


@dataclass
class OptimizationResult:
    best_parameters: Dict[str, float]
    best_reward: float
    best_expression: float
    target_expression: float
    convergence_history: List[float]
    parameter_history: List[Dict[str, float]]
    total_episodes: int
    success: bool
    message: str

    def to_dict(self) -> dict:
        return {
            "best_parameters": self.best_parameters,
            "best_reward": self.best_reward,
            "best_expression": self.best_expression,
            "target_expression": self.target_expression,
            "convergence_history": self.convergence_history,
            "parameter_history": self.parameter_history[-20:],
            "total_episodes": self.total_episodes,
            "success": self.success,
            "message": self.message,
        }


class PPOAgent:
    """
    PPO (Proximal Policy Optimization) agent for continuous parameter optimization.

    Uses clipped surrogate objective with GAE (Generalized Advantage Estimation).
    Supports both linear and log-scale parameter search spaces.
    """

    def __init__(
        self,
        state_dim: int,
        action_dim: int,
        parameter_bounds: List[ParameterBounds],
        config: OptimizationConfig,
    ):
        self.state_dim = state_dim
        self.action_dim = action_dim
        self.parameter_bounds = parameter_bounds
        self.config = config

        self.policy_net = self._build_mlp(state_dim, action_dim * 2, config.hidden_size, config.num_layers)
        self.value_net = self._build_mlp(state_dim, 1, config.hidden_size, config.num_layers)

        self.optimizer_policy = None
        self.optimizer_value = None

        self._init_networks()

    def _build_mlp(self, input_dim: int, output_dim: int, hidden_size: int, num_layers: int):
        layers = []
        prev_dim = input_dim
        for _ in range(num_layers):
            layers.append({
                'weights': np.random.randn(prev_dim, hidden_size) * np.sqrt(2.0 / prev_dim),
                'bias': np.zeros(hidden_size)
            })
            prev_dim = hidden_size
        layers.append({
            'weights': np.random.randn(prev_dim, output_dim) * np.sqrt(2.0 / prev_dim),
            'bias': np.zeros(output_dim)
        })
        return layers

    def _init_networks(self):
        self.optimizer_policy = {
            'm_w': [np.zeros_like(l['weights']) for l in self.policy_net],
            'v_w': [np.zeros_like(l['weights']) for l in self.policy_net],
            'm_b': [np.zeros_like(l['bias']) for l in self.policy_net],
            'v_b': [np.zeros_like(l['bias']) for l in self.policy_net],
        }
        self.optimizer_value = {
            'm_w': [np.zeros_like(l['weights']) for l in self.value_net],
            'v_w': [np.zeros_like(l['weights']) for l in self.value_net],
            'm_b': [np.zeros_like(l['bias']) for l in self.value_net],
            'v_b': [np.zeros_like(l['bias']) for l in self.value_net],
        }

    def _forward(self, network: List[Dict], x: np.ndarray) -> np.ndarray:
        h = x
        for i, layer in enumerate(network):
            h = h @ layer['weights'] + layer['bias']
            if i < len(network) - 1:
                h = np.tanh(h)
        return h

    def _backward(self, network: List[Dict], x: np.ndarray, grad_output: np.ndarray):
        activations = [x]
        h = x
        for i, layer in enumerate(network):
            h = h @ layer['weights'] + layer['bias']
            if i < len(network) - 1:
                h = np.tanh(h)
            activations.append(h)

        grads_w = []
        grads_b = []

        for i in reversed(range(len(network))):
            if i < len(network) - 1:
                grad_output = grad_output * (1 - activations[i + 1] ** 2)

            grads_w.insert(0, activations[i].T @ grad_output)
            grads_b.insert(0, grad_output.sum(axis=0))

            if i > 0:
                grad_output = grad_output @ network[i]['weights'].T

        return grads_w, grads_b

    def get_action(self, state: np.ndarray) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
        output = self._forward(self.policy_net, state)
        mean = output[..., :self.action_dim]
        log_std = output[..., self.action_dim:]
        std = np.exp(log_std)

        action = mean + np.random.randn(self.action_dim) * std

        log_prob = -0.5 * ((action - mean) / std) ** 2 - 0.5 * np.log(2 * np.pi) - log_std
        log_prob = log_prob.sum(axis=-1)

        return action, log_prob, mean

    def get_value(self, state: np.ndarray) -> np.ndarray:
        return self._forward(self.value_net, state).squeeze(-1)

    def update(
        self,
        states: np.ndarray,
        actions: np.ndarray,
        old_log_probs: np.ndarray,
        advantages: np.ndarray,
        returns: np.ndarray,
    ):
        output = self._forward(self.policy_net, states)
        mean = output[..., :self.action_dim]
        log_std = output[..., self.action_dim:]
        std = np.exp(log_std)

        new_log_probs = -0.5 * ((actions - mean) / std) ** 2 - 0.5 * np.log(2 * np.pi) - log_std
        new_log_probs = new_log_probs.sum(axis=-1)

        ratio = np.exp(new_log_probs - old_log_probs)
        clipped_ratio = np.clip(ratio, 1 - self.config.clip_epsilon, 1 + self.config.clip_epsilon)

        policy_loss = -np.minimum(ratio * advantages, clipped_ratio * advantages).mean()

        values = self.get_value(states)
        value_loss = np.mean((values - returns) ** 2)

        entropy = -0.5 * (1 + np.log(2 * np.pi * std ** 2)).sum(axis=-1).mean()

        loss = policy_loss + self.config.value_coefficient * value_loss - self.config.entropy_coefficient * entropy

        grad_output = np.array([[loss]])
        grads_w, grads_b = self._backward(self.policy_net, states, grad_output)

        lr = self.config.learning_rate
        beta1, beta2, eps = 0.9, 0.999, 1e-8

        for i, (gw, gb) in enumerate(zip(grads_w, grads_b)):
            opt = self.optimizer_policy
            opt['m_w'][i] = beta1 * opt['m_w'][i] + (1 - beta1) * gw
            opt['v_w'][i] = beta2 * opt['v_w'][i] + (1 - beta2) * (gw ** 2)
            opt['m_b'][i] = beta1 * opt['m_b'][i] + (1 - beta1) * gb
            opt['v_b'][i] = beta2 * opt['v_b'][i] + (1 - beta2) * (gb ** 2)

            m_hat_w = opt['m_w'][i] / (1 - beta1 ** (i + 1))
            v_hat_w = opt['v_w'][i] / (1 - beta2 ** (i + 1))
            m_hat_b = opt['m_b'][i] / (1 - beta1 ** (i + 1))
            v_hat_b = opt['v_b'][i] / (1 - beta2 ** (i + 1))

            self.policy_net[i]['weights'] -= lr * m_hat_w / (np.sqrt(v_hat_w) + eps)
            self.policy_net[i]['bias'] -= lr * m_hat_b / (np.sqrt(v_hat_b) + eps)

        return policy_loss, value_loss, entropy


class CircuitEnvironment:
    """
    RL environment for genetic circuit parameter optimization.

    State: current parameter values + expression levels
    Action: parameter adjustments
    Reward: closeness to target expression + penalty for parameter extremes
    """

    def __init__(
        self,
        circuit_structure: Dict,
        parameter_bounds: List[ParameterBounds],
        config: OptimizationConfig,
    ):
        self.circuit_structure = circuit_structure
        self.parameter_bounds = parameter_bounds
        self.config = config
        self.current_parameters = self._sample_initial_parameters()
        self.current_expression = 0.0
        self.step_count = 0

    def _sample_initial_parameters(self) -> Dict[str, float]:
        params = {}
        for bound in self.parameter_bounds:
            if bound.initial_value is not None:
                params[bound.name] = bound.initial_value
            elif bound.log_scale:
                params[bound.name] = np.exp(
                    np.random.uniform(np.log(bound.lower), np.log(bound.upper))
                )
            else:
                params[bound.name] = np.random.uniform(bound.lower, bound.upper)
        return params

    def reset(self) -> np.ndarray:
        self.current_parameters = self._sample_initial_parameters()
        self.current_expression = self._simulate_expression(self.current_parameters)
        self.step_count = 0
        return self._get_state()

    def _get_state(self) -> np.ndarray:
        param_values = [self.current_parameters.get(b.name, 0.0) for b in self.parameter_bounds]
        error = self.current_expression - self.config.target_value
        state = np.array(param_values + [error])
        return state

    def _simulate_expression(self, parameters: Dict[str, float]) -> float:
        from core.ode_simulator import ODESimulator, SimulationConfig

        simulator = ODESimulator()
        species_ids, ode_func, _ = simulator.build_standard_circuit_ode(
            self.circuit_structure, parameters
        )

        ic = {sid: 0.0 for sid in species_ids}
        config = SimulationConfig(
            t_end=self.config.simulation_t_end,
            t_points=self.config.simulation_t_points,
        )
        result = simulator.simulate(ic, config)

        if result.success and self.config.target_species in result.species_trajectories:
            traj = result.species_trajectories[self.config.target_species]
            last_10pct = traj[-len(traj) // 10:]
            return float(np.mean(last_10pct))
        return 0.0

    def step(self, action: np.ndarray) -> Tuple[np.ndarray, float, bool, Dict]:
        for i, bound in enumerate(self.parameter_bounds):
            adjustment = action[i] * 0.1
            new_val = self.current_parameters[bound.name] + adjustment

            if bound.log_scale:
                new_val = np.clip(np.log(new_val), np.log(bound.lower), np.log(bound.upper))
                new_val = np.exp(new_val)
            else:
                new_val = np.clip(new_val, bound.lower, bound.upper)

            self.current_parameters[bound.name] = new_val

        self.current_expression = self._simulate_expression(self.current_parameters)

        error = abs(self.current_expression - self.config.target_value)
        normalized_error = error / max(self.config.target_value, 1e-6)

        reward = -normalized_error

        if normalized_error < self.config.tolerance:
            reward += 10.0

        self.step_count += 1
        done = self.step_count >= self.config.max_steps_per_episode or normalized_error < self.config.tolerance

        info = {
            "expression": self.current_expression,
            "target": self.config.target_value,
            "error": error,
            "normalized_error": normalized_error,
            "parameters": dict(self.current_parameters),
        }

        return self._get_state(), reward, done, info


class CircuitOptimizer:
    """
    High-level optimizer that combines PPO agent with circuit environment.

    Optimizes genetic circuit parameters to achieve target protein expression levels.
    """

    def __init__(self, config: OptimizationConfig):
        self.config = config
        self.result: Optional[OptimizationResult] = None

    def optimize(
        self,
        circuit_structure: Dict,
        parameter_bounds: List[ParameterBounds],
    ) -> OptimizationResult:
        env = CircuitEnvironment(circuit_structure, parameter_bounds, self.config)

        state_dim = len(parameter_bounds) + 1
        action_dim = len(parameter_bounds)

        agent = PPOAgent(state_dim, action_dim, parameter_bounds, self.config)

        best_parameters = None
        best_reward = -float('inf')
        best_expression = 0.0
        convergence_history = []
        parameter_history = []

        for episode in range(self.config.max_episodes):
            state = env.reset()
            episode_reward = 0
            episode_buffer = []

            for step in range(self.config.max_steps_per_episode):
                action, log_prob, _ = agent.get_action(state)
                next_state, reward, done, info = env.step(action)
                episode_buffer.append((state, action, log_prob, reward, next_state, done))
                state = next_state
                episode_reward += reward

                if info["expression"] > best_expression:
                    best_expression = info["expression"]
                    best_parameters = dict(info["parameters"])

                if done:
                    break

            convergence_history.append(best_expression)
            parameter_history.append(dict(env.current_parameters))

            if len(episode_buffer) >= self.config.batch_size:
                states = np.array([b[0] for b in episode_buffer])
                actions = np.array([b[1] for b in episode_buffer])
                old_log_probs = np.array([b[2] for b in episode_buffer])
                rewards = np.array([b[3] for b in episode_buffer])
                next_states = np.array([b[4] for b in episode_buffer])
                dones = np.array([b[5] for b in episode_buffer])

                values = agent.get_value(states)
                next_values = agent.get_value(next_states)

                deltas = rewards + self.config.gamma * next_values * (1 - dones) - values
                advantages = np.zeros_like(deltas)
                returns = np.zeros_like(deltas)

                gae = 0
                for t in reversed(range(len(deltas))):
                    gae = deltas[t] + self.config.gamma * self.config.gae_lambda * (1 - dones[t]) * gae
                    advantages[t] = gae
                    returns[t] = advantages[t] + values[t]

                advantages = (advantages - advantages.mean()) / (advantages.std() + 1e-8)

                agent.update(states, actions, old_log_probs, advantages, returns)
                episode_buffer = []

        success = best_expression is not None and abs(best_expression - self.config.target_value) / max(self.config.target_value, 1e-6) < self.config.tolerance * 5

        message = f"Best expression: {best_expression:.4f} (target: {self.config.target_value:.4f})" if best_parameters else "No valid parameters found"

        self.result = OptimizationResult(
            best_parameters=best_parameters or {},
            best_reward=best_reward,
            best_expression=best_expression,
            target_expression=self.config.target_value,
            convergence_history=convergence_history,
            parameter_history=parameter_history,
            total_episodes=self.config.max_episodes,
            success=success,
            message=message,
        )

        return self.result

    def grid_search(
        self,
        circuit_structure: Dict,
        parameter_bounds: List[ParameterBounds],
        num_points: int = 10,
    ) -> OptimizationResult:
        """
        Fallback grid search optimization for simple parameter spaces.
        """
        param_arrays = []
        for bound in parameter_bounds:
            if bound.log_scale:
                param_arrays.append(np.logspace(
                    np.log10(bound.lower), np.log10(bound.upper), num_points
                ))
            else:
                param_arrays.append(np.linspace(bound.lower, bound.upper, num_points))

        best_params = None
        best_expr = 0.0
        best_reward = -float('inf')
        history = []

        indices = [0] * len(parameter_bounds)
        while True:
            params = {}
            for i, bound in enumerate(parameter_bounds):
                params[bound.name] = param_arrays[i][indices[i]]

            env = CircuitEnvironment(circuit_structure, parameter_bounds, self.config)
            env.current_parameters = params
            expression = env._simulate_expression(params)
            error = abs(expression - self.config.target_value) / max(self.config.target_value, 1e-6)
            reward = -error

            history.append(expression)
            if reward > best_reward:
                best_reward = reward
                best_expr = expression
                best_params = dict(params)

            j = len(parameter_bounds) - 1
            while j >= 0:
                indices[j] += 1
                if indices[j] < num_points:
                    break
                indices[j] = 0
                j -= 1
            if j < 0:
                break

        success = abs(best_expr - self.config.target_value) / max(self.config.target_value, 1e-6) < self.config.tolerance * 5

        return OptimizationResult(
            best_parameters=best_params or {},
            best_reward=best_reward,
            best_expression=best_expr,
            target_expression=self.config.target_value,
            convergence_history=history,
            parameter_history=[best_params] if best_params else [],
            total_episodes=len(history),
            success=success,
            message=f"Grid search best: {best_expr:.4f} (target: {self.config.target_value:.4f})",
        )


def optimize_circuit_parameters(
    circuit_structure: Dict,
    target_species: str,
    target_value: float,
    parameter_bounds: Optional[List[Dict]] = None,
    config: Optional[Dict] = None,
    method: str = "ppo",
) -> OptimizationResult:
    """
    Convenience function to optimize circuit parameters.

    Args:
        circuit_structure: Circuit structure definition
        target_species: Name of the species to optimize (e.g., "protein_A")
        target_value: Target expression level
        parameter_bounds: List of parameter bounds dicts
        config: Optimization configuration
        method: "ppo" or "grid"

    Returns:
        OptimizationResult with best parameters and expression
    """
    opt_config = OptimizationConfig(
        target_species=target_species,
        target_value=target_value,
    )
    if config:
        for key, value in config.items():
            setattr(opt_config, key, value)

    if parameter_bounds is None:
        parameter_bounds = [
            {"name": "alpha_1", "lower": 0.1, "upper": 100.0, "log_scale": True},
            {"name": "beta_1", "lower": 0.1, "upper": 50.0, "log_scale": True},
            {"name": "delta_A", "lower": 0.01, "upper": 1.0, "log_scale": True},
        ]

    bounds = [ParameterBounds(**b) for b in parameter_bounds]

    optimizer = CircuitOptimizer(opt_config)

    if method == "grid":
        return optimizer.grid_search(circuit_structure, bounds)
    else:
        return optimizer.optimize(circuit_structure, bounds)


def get_default_parameter_bounds(circuit_structure: Dict) -> List[ParameterBounds]:
    """Generate default parameter bounds for a circuit structure."""
    bounds = []
    genes = circuit_structure.get("genes", {})
    promoters = circuit_structure.get("promoters", {})

    for i, gene_id in enumerate(genes.keys()):
        idx = i + 1
        bounds.append(ParameterBounds(
            name=f"alpha_{idx}",
            lower=0.1,
            upper=100.0,
            log_scale=True,
            initial_value=10.0
        ))
        bounds.append(ParameterBounds(
            name=f"beta_{idx}",
            lower=0.1,
            upper=50.0,
            log_scale=True,
            initial_value=5.0
        ))

    for i, p_id in enumerate(promoters.keys()):
        idx = i + 1
        p_info = promoters[p_id]
        if p_info.get("type") == "regulated":
            bounds.append(ParameterBounds(
                name=f"Kd_{idx}",
                lower=0.01,
                upper=10.0,
                log_scale=True,
                initial_value=1.0
            ))
            bounds.append(ParameterBounds(
                name=f"n_{idx}",
                lower=1.0,
                upper=4.0,
                log_scale=False,
                initial_value=2.0
            ))

    return bounds
