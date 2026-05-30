"""
ODE Simulator Module
Simulates genetic circuit dynamics using Ordinary Differential Equations.
Supports multiple solvers (LSODA, RK4, Euler) and parameter scanning.
"""

import numpy as np
from scipy.integrate import odeint, solve_ivp
from typing import Dict, List, Optional, Callable, Tuple
from dataclasses import dataclass, field
import json
import time


@dataclass
class SimulationConfig:
    t_start: float = 0.0
    t_end: float = 100.0
    t_points: int = 1000
    method: str = "LSODA"
    rtol: float = 1e-6
    atol: float = 1e-9
    max_step: float = 0.0
    min_step: float = 0.0


@dataclass
class SimulationResult:
    time_points: np.ndarray
    species_trajectories: Dict[str, np.ndarray]
    species_ids: List[str]
    config: SimulationConfig
    success: bool = True
    message: str = ""
    computation_time: float = 0.0

    def to_dict(self) -> dict:
        return {
            "time_points": self.time_points.tolist(),
            "species_trajectories": {
                k: v.tolist() for k, v in self.species_trajectories.items()
            },
            "species_ids": self.species_ids,
            "config": {
                "t_start": self.config.t_start,
                "t_end": self.config.t_end,
                "t_points": self.config.t_points,
                "method": self.config.method,
                "rtol": self.config.rtol,
                "atol": self.config.atol,
            },
            "success": self.success,
            "message": self.message,
            "computation_time": self.computation_time,
        }

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), indent=2)


class ODESimulator:
    """
    ODE-based simulator for genetic circuit dynamics.

    Supports:
    - Hill function kinetics (activation/repression)
    - Constitutive expression
    - Protein/mRNA degradation
    - Translational efficiency
    - Parameter scanning
    """

    def __init__(self):
        self._species_ids: List[str] = []
        self._ode_func: Optional[Callable] = None
        self._params: Dict[str, float] = {}

    def build_standard_circuit_ode(
        self,
        circuit_structure: Dict,
        parameters: Optional[Dict[str, float]] = None,
    ) -> Tuple[List[str], Callable, Dict[str, float]]:
        """
        Build ODE function for a standard genetic circuit.

        Circuit structure format:
        {
            "promoters": {
                "P1": {"type": "constitutive", "strength": "alpha_1"},
                "P2": {"type": "regulated", "regulator": "protein_X", "mode": "activation|repression", "hill_coeff": 2.0, "Kd": "Kd_1"}
            },
            "genes": {
                "gene_1": {"promoter": "P1", "rbs": "RBS_strong", "protein": "protein_A", "degradation": "delta_A"},
                "gene_2": {"promoter": "P2", "rbs": "RBS_medium", "protein": "protein_B", "degradation": "delta_B"}
            },
            "interactions": [...]
        }
        """
        default_params = {
            "alpha_1": 10.0,
            "alpha_2": 10.0,
            "alpha_3": 10.0,
            "Kd_1": 1.0,
            "Kd_2": 1.0,
            "Kd_3": 1.0,
            "n_1": 2.0,
            "n_2": 2.0,
            "n_3": 2.0,
            "beta_1": 5.0,
            "beta_2": 5.0,
            "beta_3": 5.0,
            "delta_A": 0.1,
            "delta_B": 0.1,
            "delta_C": 0.1,
            "delta_mA": 0.5,
            "delta_mB": 0.5,
            "delta_mC": 0.5,
            "leakiness": 0.01,
        }

        if parameters:
            default_params.update(parameters)
        self._params = default_params

        self._species_ids = []
        promoters = circuit_structure.get("promoters", {})
        genes = circuit_structure.get("genes", {})

        gene_order = list(genes.keys())

        for gene_id in gene_order:
            gene_info = genes[gene_id]
            protein = gene_info.get("protein", f"protein_{gene_id}")
            mrna = f"mRNA_{protein}"
            if mrna not in self._species_ids:
                self._species_ids.append(mrna)
            if protein not in self._species_ids:
                self._species_ids.append(protein)

        _species_ids_snapshot = list(self._species_ids)
        _n_species = len(_species_ids_snapshot)

        gene_param_indices = {}
        for idx, gene_id in enumerate(gene_order):
            gene_param_indices[gene_id] = idx + 1

        regulator_species_map = {}
        for gene_id in gene_order:
            gene_info = genes[gene_id]
            protein = gene_info.get("protein", f"protein_{gene_id}")
            mrna = f"mRNA_{protein}"
            regulator_species_map[protein] = (_species_ids_snapshot.index(mrna), _species_ids_snapshot.index(protein))

        def hill_activation(regulator_conc, Kd, n, alpha_max, leakiness):
            if regulator_conc <= 0:
                return alpha_max * leakiness
            hill = (regulator_conc / Kd) ** n
            return alpha_max * leakiness + alpha_max * (1 - leakiness) * hill / (1 + hill)

        def hill_repression(regulator_conc, Kd, n, alpha_max, leakiness):
            if regulator_conc <= 0:
                return alpha_max
            hill = (regulator_conc / Kd) ** n
            return alpha_max * leakiness + alpha_max * (1 - leakiness) / (1 + hill)

        def ode_func(y, t):
            dydt = np.zeros(_n_species)

            for gene_id in gene_order:
                gene_info = genes[gene_id]
                protein = gene_info.get("protein", f"protein_{gene_id}")
                mrna = f"mRNA_{protein}"

                p_idx = gene_param_indices[gene_id]

                if mrna not in _species_ids_snapshot or protein not in _species_ids_snapshot:
                    continue

                mrna_idx = _species_ids_snapshot.index(mrna)
                protein_idx = _species_ids_snapshot.index(protein)

                promoter_id = gene_info.get("promoter")
                promoter_info = promoters.get(promoter_id, {"type": "constitutive", "strength": "alpha_1"})

                if promoter_info["type"] == "constitutive":
                    alpha_key = promoter_info.get("strength", f"alpha_{p_idx}")
                    alpha = default_params.get(alpha_key, 10.0)
                    transcription_rate = alpha

                elif promoter_info["type"] == "regulated":
                    regulator = promoter_info.get("regulator", "")
                    mode = promoter_info.get("mode", "activation")
                    n = default_params.get(f"n_{p_idx}", 2.0)
                    Kd = default_params.get(f"Kd_{p_idx}", 1.0)
                    alpha_key = promoter_info.get("strength", f"alpha_{p_idx}")
                    alpha = default_params.get(alpha_key, 10.0)
                    leak = default_params.get("leakiness", 0.01)

                    if regulator in _species_ids_snapshot:
                        reg_idx = _species_ids_snapshot.index(regulator)
                        reg_conc = y[reg_idx]
                    else:
                        reg_conc = 0.0

                    if mode == "activation":
                        transcription_rate = hill_activation(reg_conc, Kd, n, alpha, leak)
                    else:
                        transcription_rate = hill_repression(reg_conc, Kd, n, alpha, leak)
                else:
                    transcription_rate = 1.0

                rbs_key = gene_info.get("rbs", f"beta_{p_idx}")
                translation_rate = default_params.get(rbs_key, 5.0)

                mrna_deg_key = gene_info.get("mrna_degradation", f"delta_m{protein[-1]}")
                mrna_deg = default_params.get(mrna_deg_key, 0.5)

                protein_deg_key = gene_info.get("degradation", f"delta_{protein[-1]}")
                protein_deg = default_params.get(protein_deg_key, 0.1)

                dydt[mrna_idx] = transcription_rate - mrna_deg * y[mrna_idx]
                dydt[protein_idx] = translation_rate * y[mrna_idx] - protein_deg * y[protein_idx]

            return dydt

        self._ode_func = ode_func
        return self._species_ids, ode_func, default_params

    def build_custom_ode(
        self,
        species_ids: List[str],
        ode_function: Callable,
        parameters: Optional[Dict[str, float]] = None,
    ) -> Tuple[List[str], Callable, Dict[str, float]]:
        """Build a custom ODE system from user-defined function."""
        self._species_ids = species_ids
        self._ode_func = ode_function
        self._params = parameters or {}
        return self._species_ids, self._ode_func, self._params

    def simulate(
        self,
        initial_conditions: Dict[str, float],
        config: Optional[SimulationConfig] = None,
    ) -> SimulationResult:
        """
        Run the ODE simulation.

        Args:
            initial_conditions: Dict mapping species ID to initial value
            config: SimulationConfig with solver settings

        Returns:
            SimulationResult with trajectories
        """
        if config is None:
            config = SimulationConfig()

        start_time = time.time()

        y0 = np.array([initial_conditions.get(sid, 0.0) for sid in self._species_ids])
        t_span = np.linspace(config.t_start, config.t_end, config.t_points)

        try:
            if config.method == "LSODA":
                sol = odeint(
                    self._ode_func, y0, t_span,
                    full_output=False,
                    rtol=config.rtol,
                    atol=config.atol,
                    mxstep=5000,
                )
                success = True
                message = "Simulation completed successfully"

            elif config.method == "RK45":
                sol_wrapper = solve_ivp(
                    self._ode_func,
                    [config.t_start, config.t_end],
                    y0,
                    method="RK45",
                    t_eval=t_span,
                    rtol=config.rtol,
                    atol=config.atol,
                    max_step=config.max_step if config.max_step > 0 else np.inf,
                )
                sol = sol_wrapper.y.T
                success = sol_wrapper.success
                message = sol_wrapper.message

            elif config.method == "Euler":
                sol = self._euler_method(y0, t_span)
                success = True
                message = "Euler method simulation completed"

            else:
                sol = odeint(self._ode_func, y0, t_span, rtol=config.rtol, atol=config.atol)
                success = True
                message = f"Simulation completed with {config.method}"

            trajectories = {}
            for i, sid in enumerate(self._species_ids):
                trajectories[sid] = sol[:, i] if sol.ndim == 2 else sol

            comp_time = time.time() - start_time

            return SimulationResult(
                time_points=t_span,
                species_trajectories=trajectories,
                species_ids=self._species_ids,
                config=config,
                success=success,
                message=message,
                computation_time=comp_time,
            )

        except Exception as e:
            comp_time = time.time() - start_time
            return SimulationResult(
                time_points=t_span,
                species_trajectories={sid: np.zeros_like(t_span) for sid in self._species_ids},
                species_ids=self._species_ids,
                config=config,
                success=False,
                message=f"Simulation error: {str(e)}",
                computation_time=comp_time,
            )

    def _euler_method(self, y0: np.ndarray, t_span: np.ndarray) -> np.ndarray:
        """Simple Euler method for ODE integration."""
        n_steps = len(t_span)
        n_species = len(y0)
        sol = np.zeros((n_steps, n_species))
        sol[0] = y0

        for i in range(1, n_steps):
            dt = t_span[i] - t_span[i - 1]
            dydt = self._ode_func(sol[i - 1], t_span[i - 1])
            sol[i] = sol[i - 1] + dt * dydt

        return sol

    def parameter_scan(
        self,
        param_name: str,
        param_values: List[float],
        initial_conditions: Dict[str, float],
        config: Optional[SimulationConfig] = None,
    ) -> Dict[float, SimulationResult]:
        """
        Run parameter scanning: simulate with different parameter values.

        Args:
            param_name: Name of the parameter to scan
            param_values: List of parameter values to test
            initial_conditions: Initial species concentrations
            config: Simulation configuration

        Returns:
            Dict mapping parameter value to SimulationResult
        """
        results = {}
        original_value = self._params.get(param_name)

        for val in param_values:
            self._params[param_name] = val
            result = self.simulate(initial_conditions, config)
            results[val] = result

        if original_value is not None:
            self._params[param_name] = original_value

        return results

    def steady_state_analysis(
        self,
        initial_conditions: Dict[str, float],
        config: Optional[SimulationConfig] = None,
        tolerance: float = 1e-6,
        max_time: float = 1000.0,
    ) -> Dict[str, float]:
        """
        Estimate steady-state values by running simulation until convergence.

        Returns:
            Dict mapping species ID to steady-state value
        """
        if config is None:
            config = SimulationConfig(t_end=max_time, t_points=5000)

        result = self.simulate(initial_conditions, config)

        if not result.success:
            return {}

        steady_states = {}
        for sid in self._species_ids:
            traj = result.species_trajectories[sid]
            if len(traj) > 10:
                last_10pct = traj[-len(traj) // 10:]
                if np.std(last_10pct) < tolerance:
                    steady_states[sid] = np.mean(last_10pct)
                else:
                    steady_states[sid] = traj[-1]
            else:
                steady_states[sid] = traj[-1]

        return steady_states


def genes_list_index(genes: Dict, gene_id: str) -> int:
    """Helper to get index of a gene in the genes dictionary."""
    return list(genes.keys()).index(gene_id)


def simulate_circuit(
    circuit_structure: Dict,
    initial_conditions: Dict[str, float],
    parameters: Optional[Dict[str, float]] = None,
    config: Optional[SimulationConfig] = None,
) -> SimulationResult:
    """Convenience function to simulate a genetic circuit."""
    simulator = ODESimulator()
    simulator.build_standard_circuit_ode(circuit_structure, parameters)
    return simulator.simulate(initial_conditions, config)


def get_steady_states(
    circuit_structure: Dict,
    initial_conditions: Dict[str, float],
    parameters: Optional[Dict[str, float]] = None,
    max_time: float = 1000.0,
) -> Dict[str, float]:
    """Convenience function to get steady states."""
    simulator = ODESimulator()
    simulator.build_standard_circuit_ode(circuit_structure, parameters)
    return simulator.steady_state_analysis(initial_conditions, max_time=max_time)
