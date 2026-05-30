"""
SBML Builder Module
Converts genetic circuit designs into SBML format for simulation and exchange.
"""

import libsbml
from typing import Dict, List, Optional
import json


class SBMLBuilder:
    """Builds SBML documents from genetic circuit designs."""

    def __init__(self):
        self._document = None
        self._model = None
        self._species_map: Dict[str, libsbml.Species] = {}
        self._compartment: Optional[libsbml.Compartment] = None

    def build_from_circuit(self, circuit_design: Dict) -> str:
        """
        Build an SBML document from a genetic circuit design.

        circuit_design format:
        {
            "name": "circuit_name",
            "description": "...",
            "parts": [...],
            "interactions": [...],
            "parameters": {...}
        }
        """
        self._document = libsbml.SBMLDocument(3, 1)
        self._model = self._document.createModel()
        self._model.setId(circuit_design.get("name", "genetic_circuit"))
        self._model.setName(circuit_design.get("name", "Genetic Circuit"))

        self._create_compartment()
        self._create_unit_definitions()

        parts = circuit_design.get("parts", [])
        interactions = circuit_design.get("interactions", [])
        parameters = circuit_design.get("parameters", {})

        self._add_global_parameters(parameters)
        self._extract_species_from_parts(parts)
        self._create_reactions(parts, interactions, parameters)

        return libsbml.writeSBMLToString(self._document)

    def _create_compartment(self):
        """Create a default compartment (cell)."""
        self._compartment = self._model.createCompartment()
        self._compartment.setId("cell")
        self._compartment.setName("Cell")
        self._compartment.setSize(1e-15)
        self._compartment.setUnits("litre")
        self._compartment.setConstant(True)

    def _create_unit_definitions(self):
        """Create standard unit definitions."""
        unit_defs = [
            ("time", "second", 1.0),
            ("substance", "mole", 1.0),
            ("volume", "litre", 1.0),
        ]

        for ud_id, kind_id, multiplier in unit_defs:
            ud = self._model.createUnitDefinition()
            ud.setId(ud_id)
            unit = ud.createUnit()
            unit.setKind(libsbml.UnitKind_forName(kind_id))
            unit.setMultiplier(multiplier)
            unit.setScale(0)
            unit.setExponent(1)

        self._model.setTimeUnits("time")
        self._model.setSubstanceUnits("substance")
        self._model.setVolumeUnits("volume")

    def _add_global_parameters(self, parameters: Dict):
        """Add global parameters to the model."""
        for param_name, param_value in parameters.items():
            param = self._model.createParameter()
            param.setId(str(param_name))
            param.setName(str(param_name))
            param.setValue(float(param_value))
            param.setConstant(True)

    def _extract_species_from_parts(self, parts: List[Dict]):
        """Extract species (mRNA, protein) from circuit parts."""
        for part in parts:
            part_type = part.get("type", "").lower()
            name = part.get("name", f"part_{part.get('id', '')}")

            if part_type == "cds" or part_type == "gene":
                protein_name = part.get("protein_name", f"protein_{name}")
                mrna_name = f"mRNA_{protein_name}"

                self._add_species(mrna_name, f"mRNA of {protein_name}", 0.0, False)
                self._add_species(protein_name, f"Protein {protein_name}", 0.0, False)

            elif part_type == "promoter":
                pass

            elif part_type == "rbs":
                pass

            elif part_type == "terminator":
                pass

    def _add_species(
        self,
        species_id: str,
        name: str,
        initial_amount: float,
        constant: bool = False,
        boundary_condition: bool = False,
    ):
        """Add a species to the model."""
        if species_id in self._species_map:
            return

        species = self._model.createSpecies()
        species.setId(species_id)
        species.setName(name)
        species.setCompartment("cell")
        species.setInitialAmount(initial_amount)
        species.setConstant(constant)
        species.setBoundaryCondition(boundary_condition)
        species.setHasOnlySubstanceUnits(False)

        self._species_map[species_id] = species

    def _create_reactions(
        self,
        parts: List[Dict],
        interactions: List[Dict],
        parameters: Dict,
    ):
        """Create transcription and translation reactions."""
        cds_parts = [p for p in parts if p.get("type", "").lower() in ("cds", "gene")]

        for i, cds in enumerate(cds_parts):
            protein_name = cds.get("protein_name", f"protein_{cds.get('name', f'gene_{i}')}")
            mrna_name = f"mRNA_{protein_name}"

            promoter_id = cds.get("promoter", f"P{i+1}")
            promoter_info = cds.get("promoter_info", {})

            transcription_reaction = self._model.createReaction()
            transcription_reaction.setId(f"transcription_{protein_name}")
            transcription_reaction.setName(f"Transcription of {protein_name}")
            transcription_reaction.setReversible(False)
            transcription_reaction.setFast(False)

            product = transcription_reaction.createProduct()
            product.setSpecies(mrna_name)
            product.setStoichiometry(1.0)
            product.setConstant(False)

            kl = transcription_reaction.createKineticLaw()
            alpha = parameters.get(f"alpha_{i+1}", 10.0)
            if promoter_info.get("type") == "regulated":
                regulator = promoter_info.get("regulator", "")
                mode = promoter_info.get("mode", "activation")
                Kd = parameters.get(f"Kd_{i+1}", 1.0)
                n = parameters.get(f"n_{i+1}", 2.0)
                leak = parameters.get("leakiness", 0.01)

                if mode == "activation":
                    math_str = f"{alpha} * {leak} + {alpha} * (1 - {leak}) * ({regulator}/{Kd})^{n} / (1 + ({regulator}/{Kd})^{n})"
                else:
                    math_str = f"{alpha} * {leak} + {alpha} * (1 - {leak}) / (1 + ({regulator}/{Kd})^{n})"
            else:
                math_str = str(alpha)

            math_ast = libsbml.parseFormula(math_str)
            if math_ast is not None:
                kl.setMath(math_ast)

            translation_reaction = self._model.createReaction()
            translation_reaction.setId(f"translation_{protein_name}")
            translation_reaction.setName(f"Translation of {protein_name}")
            translation_reaction.setReversible(False)
            translation_reaction.setFast(False)

            reactant = translation_reaction.createReactant()
            reactant.setSpecies(mrna_name)
            reactant.setStoichiometry(1.0)
            reactant.setConstant(False)

            product = translation_reaction.createProduct()
            product.setSpecies(protein_name)
            product.setStoichiometry(1.0)
            product.setConstant(False)

            kl = translation_reaction.createKineticLaw()
            beta = parameters.get(f"beta_{i+1}", 5.0)
            math_str = f"{beta} * {mrna_name}"
            math_ast = libsbml.parseFormula(math_str)
            if math_ast is not None:
                kl.setMath(math_ast)

            mrna_deg = parameters.get(f"delta_m{protein_name[-1]}", 0.5)
            protein_deg = parameters.get(f"delta_{protein_name[-1]}", 0.1)

            mrna_deg_reaction = self._model.createReaction()
            mrna_deg_reaction.setId(f"degradation_{mrna_name}")
            mrna_deg_reaction.setName(f"Degradation of {mrna_name}")
            mrna_deg_reaction.setReversible(False)

            reactant = mrna_deg_reaction.createReactant()
            reactant.setSpecies(mrna_name)
            reactant.setStoichiometry(1.0)

            kl = mrna_deg_reaction.createKineticLaw()
            math_str = f"{mrna_deg} * {mrna_name}"
            math_ast = libsbml.parseFormula(math_str)
            if math_ast is not None:
                kl.setMath(math_ast)

            protein_deg_reaction = self._model.createReaction()
            protein_deg_reaction.setId(f"degradation_{protein_name}")
            protein_deg_reaction.setName(f"Degradation of {protein_name}")
            protein_deg_reaction.setReversible(False)

            reactant = protein_deg_reaction.createReactant()
            reactant.setSpecies(protein_name)
            reactant.setStoichiometry(1.0)

            kl = protein_deg_reaction.createKineticLaw()
            math_str = f"{protein_deg} * {protein_name}"
            math_ast = libsbml.parseFormula(math_str)
            if math_ast is not None:
                kl.setMath(math_ast)


def build_sbml_from_circuit(circuit_design: Dict) -> str:
    """Convenience function to build SBML from circuit design."""
    builder = SBMLBuilder()
    return builder.build_from_circuit(circuit_design)


def create_toggle_switch_sbml() -> str:
    """Create a classic genetic toggle switch SBML model."""
    circuit = {
        "name": "ToggleSwitch",
        "description": "Genetic toggle switch with two repressors",
        "parts": [
            {
                "id": 1,
                "name": "lacI_gene",
                "type": "cds",
                "protein_name": "LacI",
                "promoter": "P2",
                "promoter_info": {
                    "type": "regulated",
                    "regulator": "TetR",
                    "mode": "repression"
                }
            },
            {
                "id": 2,
                "name": "tetR_gene",
                "type": "cds",
                "protein_name": "TetR",
                "promoter": "P1",
                "promoter_info": {
                    "type": "regulated",
                    "regulator": "LacI",
                    "mode": "repression"
                }
            }
        ],
        "parameters": {
            "alpha_1": 10.0,
            "alpha_2": 10.0,
            "Kd_1": 1.0,
            "Kd_2": 1.0,
            "n_1": 2.0,
            "n_2": 2.0,
            "beta_1": 5.0,
            "beta_2": 5.0,
            "delta_L": 0.1,
            "delta_T": 0.1,
            "delta_mL": 0.5,
            "delta_mT": 0.5,
            "leakiness": 0.01,
        }
    }
    return build_sbml_from_circuit(circuit)


def create_repressilator_sbml() -> str:
    """Create the classic repressilator SBML model."""
    circuit = {
        "name": "Repressilator",
        "description": "Three-node repressilator oscillator",
        "parts": [
            {
                "id": 1,
                "name": "lacI_gene",
                "type": "cds",
                "protein_name": "LacI",
                "promoter": "P3",
                "promoter_info": {
                    "type": "regulated",
                    "regulator": "TetR",
                    "mode": "repression"
                }
            },
            {
                "id": 2,
                "name": "tetR_gene",
                "type": "cds",
                "protein_name": "TetR",
                "promoter": "P1",
                "promoter_info": {
                    "type": "regulated",
                    "regulator": "CI",
                    "mode": "repression"
                }
            },
            {
                "id": 3,
                "name": "ci_gene",
                "type": "cds",
                "protein_name": "CI",
                "promoter": "P2",
                "promoter_info": {
                    "type": "regulated",
                    "regulator": "LacI",
                    "mode": "repression"
                }
            }
        ],
        "parameters": {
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
            "delta_L": 0.1,
            "delta_T": 0.1,
            "delta_C": 0.1,
            "delta_mL": 0.5,
            "delta_mT": 0.5,
            "delta_mC": 0.5,
            "leakiness": 0.01,
        }
    }
    return build_sbml_from_circuit(circuit)
