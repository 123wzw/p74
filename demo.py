"""
Example Script - Demonstrates the SynBio Platform capabilities
"""

import sys
import os
import json

sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'backend'))

from core.sbml_builder import create_toggle_switch_sbml, create_repressilator_sbml, build_sbml_from_circuit
from core.ode_simulator import ODESimulator, SimulationConfig, simulate_circuit
from core.enzyme_checker import EnzymeChecker
from core.opentrons_integration import OpentronsProtocolGenerator


def demo_sbml():
    """Demonstrate SBML generation."""
    print("=" * 60)
    print("  SBML Generation Demo")
    print("=" * 60)

    print("\n[1] Toggle Switch SBML:")
    toggle_sbml = create_toggle_switch_sbml()
    print(f"    Generated {len(toggle_sbml)} characters of SBML")

    print("\n[2] Repressilator SBML:")
    repressilator_sbml = create_repressilator_sbml()
    print(f"    Generated {len(repressilator_sbml)} characters of SBML")

    print("\n[3] Custom Circuit SBML:")
    custom_circuit = {
        "name": "CustomExpression",
        "parts": [
            {"name": "custom_gene", "type": "cds", "protein_name": "CustomProtein"}
        ],
        "parameters": {
            "alpha_1": 15.0,
            "beta_1": 8.0,
            "delta_C": 0.15,
            "delta_mC": 0.6,
        }
    }
    custom_sbml = build_sbml_from_circuit(custom_circuit)
    print(f"    Generated {len(custom_sbml)} characters of SBML")


def demo_simulation():
    """Demonstrate ODE simulation."""
    print("\n" + "=" * 60)
    print("  ODE Simulation Demo")
    print("=" * 60)

    circuit = {
        "promoters": {
            "P1": {"type": "constitutive", "strength": "alpha_1"}
        },
        "genes": {
            "gene_1": {
                "promoter": "P1",
                "rbs": "beta_1",
                "protein": "A",
                "degradation": "delta_A"
            }
        }
    }

    config = SimulationConfig(
        t_start=0,
        t_end=50,
        t_points=500,
        method="LSODA"
    )

    print("\n[1] Running simulation...")
    result = simulate_circuit(
        circuit_structure=circuit,
        initial_conditions={"mRNA_A": 0, "protein_A": 0},
        config=config
    )

    print(f"    Success: {result.success}")
    print(f"    Time points: {len(result.time_points)}")
    print(f"    Computation time: {result.computation_time:.4f}s")
    print(f"    Species: {result.species_ids}")

    final_protein = result.species_trajectories["protein_A"][-1]
    final_mrna = result.species_trajectories["mRNA_A"][-1]
    print(f"    Final mRNA_A: {final_mrna:.4f}")
    print(f"    Final protein_A: {final_protein:.4f}")

    print("\n[2] Steady state analysis...")
    from core.ode_simulator import get_steady_states
    steady_states = get_steady_states(circuit, {"mRNA_A": 0, "protein_A": 0})
    print(f"    Steady states: {steady_states}")


def demo_enzyme_check():
    """Demonstrate enzyme site checking."""
    print("\n" + "=" * 60)
    print("  Enzyme Site Checking Demo")
    print("=" * 60)

    checker = EnzymeChecker()

    test_sequence = "ATGGAATTCGCTAGCTAGCGGATCCTTAA"
    print(f"\n[1] Checking sequence: {test_sequence}")

    result = checker.check_sequence(test_sequence, "test_seq")
    print(f"    Total sites found: {result.total_sites}")
    for site in result.sites:
        print(f"    - {site.enzyme} at position {site.position} ({site.strand} strand)")

    print("\n[2] Batch checking...")
    sequences = {
        "seq_1": "ATGGAATTCGCTAGCTAGCGGATCCTTAA",
        "seq_2": "GCTAGCTAGCTAGCTAGCTAGCTAGCTAGCTAG",
        "seq_3": "AAAAAAAAAATTTTTTTTTTGGGGGGGGGGCCCCCCCCCC"
    }

    batch_results = checker.batch_check(sequences)
    for result in batch_results:
        print(f"    {result.sequence_id}: {result.total_sites} sites, "
              f"{'OK' if not result.has_conflict else 'CONFLICT'}")

    print("\n[3] Generating report...")
    report = checker.generate_report(batch_results, output_format="text")
    print(report[:500] + "..." if len(report) > 500 else report)


def demo_opentrons():
    """Demonstrate Opentrons protocol generation."""
    print("\n" + "=" * 60)
    print("  Opentrons Protocol Generation Demo")
    print("=" * 60)

    generator = OpentronsProtocolGenerator()

    circuit_design = {
        "name": "DemoCircuit",
        "parts": [
            {"name": "Promoter", "type": "promoter", "sequence": "TTGACAATTAATCATCGGCTCGTATAATG"},
            {"name": "RBS", "type": "rbs", "sequence": "AAAGAGGAGAAA"},
            {"name": "Gene", "type": "cds", "sequence": "ATGGCTAGCAAAGGAGAAGAA"},
            {"name": "Terminator", "type": "terminator", "sequence": "CCAGGCATCAAATAAAACGAAAGGCTCAGTCGAAAGACTGGGCCTTTCGTTTTATCTG"},
        ]
    }

    print("\n[1] Generating assembly protocol...")
    assembly_protocol = generator.generate_circuit_assembly_protocol(circuit_design)
    print(f"    Protocol length: {len(assembly_protocol)} characters")
    print(f"    First 200 chars: {assembly_protocol[:200]}...")

    print("\n[2] Generating transformation protocol...")
    transformation_protocol = generator.generate_transformation_protocol(circuit_design)
    print(f"    Protocol length: {len(transformation_protocol)} characters")

    print("\n[3] Generating Golden Gate protocol...")
    gg_protocol = generator.generate_golden_gate_protocol(circuit_design["parts"])
    print(f"    Protocol length: {len(gg_protocol)} characters")


def main():
    """Run all demonstrations."""
    print("\n" + "=" * 60)
    print("  SynBio Platform - Full System Demo")
    print("=" * 60)

    try:
        demo_sbml()
    except Exception as e:
        print(f"SBML Demo Error: {e}")

    try:
        demo_simulation()
    except Exception as e:
        print(f"Simulation Demo Error: {e}")

    try:
        demo_enzyme_check()
    except Exception as e:
        print(f"Enzyme Check Demo Error: {e}")

    try:
        demo_opentrons()
    except Exception as e:
        print(f"Opentrons Demo Error: {e}")

    print("\n" + "=" * 60)
    print("  Demo Complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
