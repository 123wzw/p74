"""
Quick validation script for ODE simulator fix.
Tests toggle switch and repressilator simulations.
"""
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from core.ode_simulator import ODESimulator, SimulationConfig, simulate_circuit


def test_toggle_switch():
    """Test toggle switch simulation."""
    print("=" * 60)
    print("  Test 1: Toggle Switch (2 genes, mutual repression)")
    print("=" * 60)

    circuit = {
        "promoters": {
            "P1": {"type": "regulated", "regulator": "TetR", "mode": "repression", "strength": "alpha_1"},
            "P2": {"type": "regulated", "regulator": "LacI", "mode": "repression", "strength": "alpha_2"}
        },
        "genes": {
            "gene_1": {"promoter": "P1", "rbs": "beta_1", "protein": "LacI",
                       "degradation": "delta_I", "mrna_degradation": "delta_mI"},
            "gene_2": {"promoter": "P2", "rbs": "beta_2", "protein": "TetR",
                       "degradation": "delta_R", "mrna_degradation": "delta_mR"}
        }
    }

    params = {
        "alpha_1": 10.0, "alpha_2": 10.0,
        "Kd_1": 1.0, "Kd_2": 1.0,
        "n_1": 2.0, "n_2": 2.0,
        "beta_1": 5.0, "beta_2": 5.0,
        "delta_I": 0.1, "delta_R": 0.1,
        "delta_mI": 0.5, "delta_mR": 0.5,
        "leakiness": 0.01
    }

    try:
        simulator = ODESimulator()
        species_ids, ode_func, params_used = simulator.build_standard_circuit_ode(circuit, params)

        print(f"\n  Species IDs: {species_ids}")
        print(f"  Number of species: {len(species_ids)}")
        assert len(species_ids) == 4, f"Expected 4 species, got {len(species_ids)}"
        print("  ✓ Species count correct (4: 2 mRNAs + 2 proteins)")

        ic = {sid: 0.0 for sid in species_ids}
        ic["mRNA_LacI"] = 1.0
        ic["LacI"] = 5.0

        config = SimulationConfig(t_start=0, t_end=50, t_points=500, method="LSODA")
        result = simulator.simulate(ic, config)

        print(f"\n  Simulation success: {result.success}")
        print(f"  Message: {result.message}")
        print(f"  Computation time: {result.computation_time:.4f}s")
        print(f"  Species IDs in result: {result.species_ids}")

        assert result.success, f"Simulation failed: {result.message}"
        assert len(result.species_ids) == 4, f"Expected 4 species, got {len(result.species_ids)}"

        for sid in result.species_ids:
            traj = result.species_trajectories[sid]
            print(f"  {sid}: final={traj[-1]:.4f}, max={max(traj):.4f}")

        print("\n  ✓ Toggle switch simulation PASSED")
        return True

    except Exception as e:
        print(f"\n  ✗ Toggle switch simulation FAILED: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_single_gene():
    """Test single gene constitutive expression."""
    print("\n" + "=" * 60)
    print("  Test 2: Single Gene (constitutive expression)")
    print("=" * 60)

    circuit = {
        "promoters": {
            "P1": {"type": "constitutive", "strength": "alpha_1"}
        },
        "genes": {
            "gene_1": {"promoter": "P1", "rbs": "beta_1", "protein": "GFP",
                       "degradation": "delta_G", "mrna_degradation": "delta_mG"}
        }
    }

    try:
        result = simulate_circuit(
            circuit_structure=circuit,
            initial_conditions={},
            config=SimulationConfig(t_end=50, t_points=500)
        )

        print(f"  Species: {result.species_ids}")
        print(f"  Success: {result.success}")
        assert result.success
        assert len(result.species_ids) == 2

        print("  ✓ Single gene simulation PASSED")
        return True

    except Exception as e:
        print(f"  ✗ Failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_repressilator():
    """Test repressilator (3-gene oscillator)."""
    print("\n" + "=" * 60)
    print("  Test 3: Repressilator (3-gene cyclic repression)")
    print("=" * 60)

    circuit = {
        "promoters": {
            "P1": {"type": "regulated", "regulator": "CI", "mode": "repression", "strength": "alpha_1"},
            "P2": {"type": "regulated", "regulator": "LacI", "mode": "repression", "strength": "alpha_2"},
            "P3": {"type": "regulated", "regulator": "TetR", "mode": "repression", "strength": "alpha_3"}
        },
        "genes": {
            "gene_1": {"promoter": "P1", "rbs": "beta_1", "protein": "LacI",
                       "degradation": "delta_I", "mrna_degradation": "delta_mI"},
            "gene_2": {"promoter": "P2", "rbs": "beta_2", "protein": "TetR",
                       "degradation": "delta_R", "mrna_degradation": "delta_mR"},
            "gene_3": {"promoter": "P3", "rbs": "beta_3", "protein": "CI",
                       "degradation": "delta_C", "mrna_degradation": "delta_mC"}
        }
    }

    try:
        result = simulate_circuit(
            circuit_structure=circuit,
            initial_conditions={"LacI": 10.0},
            config=SimulationConfig(t_end=200, t_points=2000)
        )

        print(f"  Species: {result.species_ids}")
        print(f"  Success: {result.success}")
        print(f"  Computation time: {result.computation_time:.4f}s")
        assert result.success
        assert len(result.species_ids) == 6

        oscillations = 0
        for sid in result.species_ids:
            traj = result.species_trajectories[sid]
            import numpy as np
            peaks = sum(1 for i in range(1, len(traj) - 1) if traj[i] > traj[i-1] and traj[i] > traj[i+1])
            if peaks >= 2:
                oscillations += 1
            print(f"  {sid}: final={traj[-1]:.4f}, peaks={peaks}")

        print(f"\n  Oscillating species: {oscillations}/6")
        print("  ✓ Repressilator simulation PASSED")
        return True

    except Exception as e:
        print(f"  ✗ Failed: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    print("\n" + "=" * 60)
    print("  ODE Simulator Validation Suite")
    print("=" * 60)

    results = []
    results.append(("Toggle Switch", test_toggle_switch()))
    results.append(("Single Gene", test_single_gene()))
    results.append(("Repressilator", test_repressilator()))

    print("\n" + "=" * 60)
    print("  SUMMARY")
    print("=" * 60)
    for name, passed in results:
        status = "✓ PASS" if passed else "✗ FAIL"
        print(f"  {name}: {status}")

    all_passed = all(r[1] for r in results)
    if all_passed:
        print("\n  All tests passed! ✓")
        return 0
    else:
        print("\n  Some tests failed! ✗")
        return 1


if __name__ == "__main__":
    sys.exit(main())
