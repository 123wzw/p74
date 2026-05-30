"""
SBML Parser Module
Parses SBML (Systems Biology Markup Language) files for genetic circuit models.
Supports extracting species, reactions, parameters, and building ODE systems.
"""

import libsbml
import numpy as np
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field
import json


@dataclass
class Species:
    id: str
    name: str
    compartment: str
    initial_amount: float = 0.0
    initial_concentration: float = 0.0
    constant: bool = False
    boundary_condition: bool = False
    has_only_substance_units: bool = False
    units: str = ""


@dataclass
class Reaction:
    id: str
    name: str
    reactants: Dict[str, float] = field(default_factory=dict)
    products: Dict[str, float] = field(default_factory=dict)
    kinetic_law: str = ""
    parameters: Dict[str, float] = field(default_factory=dict)
    reversible: bool = False
    fast: bool = False


@dataclass
class ModelInfo:
    species: Dict[str, Species] = field(default_factory=dict)
    reactions: Dict[str, Reaction] = field(default_factory=dict)
    parameters: Dict[str, float] = field(default_factory=dict)
    compartments: Dict[str, float] = field(default_factory=dict)
    time_unit: str = ""
    substance_unit: str = ""
    volume_unit: str = ""
    area_unit: str = ""
    length_unit: str = ""


class SBMLParser:
    """Parser for SBML files representing genetic circuit models."""

    def __init__(self):
        self.model_info = ModelInfo()
        self._document = None
        self._model = None

    def parse_file(self, filepath: str) -> ModelInfo:
        """Parse an SBML file from disk."""
        self._document = libsbml.readSBML(filepath)
        if self._document.getNumErrors() > 0:
            errors = []
            for i in range(self._document.getNumErrors()):
                err = self._document.getError(i)
                errors.append(f"Line {err.getLine()}: {err.getMessage()}")
            raise ValueError(f"SBML parsing errors:\n" + "\n".join(errors))
        self._model = self._document.getModel()
        if self._model is None:
            raise ValueError("SBML file contains no model")
        return self._extract_model_info()

    def parse_string(self, sbml_string: str) -> ModelInfo:
        """Parse SBML from a string."""
        self._document = libsbml.readSBMLFromString(sbml_string)
        if self._document.getNumErrors() > 0:
            errors = []
            for i in range(self._document.getNumErrors()):
                err = self._document.getError(i)
                errors.append(f"Line {err.getLine()}: {err.getMessage()}")
            raise ValueError(f"SBML parsing errors:\n" + "\n".join(errors))
        self._model = self._document.getModel()
        if self._model is None:
            raise ValueError("SBML string contains no model")
        return self._extract_model_info()

    def _extract_model_info(self) -> ModelInfo:
        """Extract all model information from the SBML model."""
        self.model_info = ModelInfo()
        self._extract_compartments()
        self._extract_units()
        self._extract_species()
        self._extract_parameters()
        self._extract_reactions()
        return self.model_info

    def _extract_compartments(self):
        """Extract compartment information."""
        for i in range(self._model.getNumCompartments()):
            comp = self._model.getCompartment(i)
            self.model_info.compartments[comp.getId()] = comp.getSize()

    def _extract_units(self):
        """Extract unit definitions."""
        if self._model.isSetTimeUnits():
            self.model_info.time_unit = self._model.getTimeUnits()
        if self._model.isSetSubstanceUnits():
            self.model_info.substance_unit = self._model.getSubstanceUnits()
        if self._model.isSetVolumeUnits():
            self.model_info.volume_unit = self._model.getVolumeUnits()
        if self._model.isSetAreaUnits():
            self.model_info.area_unit = self._model.getAreaUnits()
        if self._model.isSetLengthUnits():
            self.model_info.length_unit = self._model.getLengthUnits()

    def _extract_species(self):
        """Extract species (molecules, proteins, mRNAs, etc.)."""
        for i in range(self._model.getNumSpecies()):
            sp = self._model.getSpecies(i)
            species = Species(
                id=sp.getId(),
                name=sp.getName() or sp.getId(),
                compartment=sp.getCompartment(),
                initial_amount=sp.getInitialAmount() if sp.isSetInitialAmount() else 0.0,
                initial_concentration=sp.getInitialConcentration() if sp.isSetInitialConcentration() else 0.0,
                constant=sp.getConstant(),
                boundary_condition=sp.getBoundaryCondition(),
                has_only_substance_units=sp.getHasOnlySubstanceUnits(),
                units=sp.getUnits() or ""
            )
            self.model_info.species[sp.getId()] = species

    def _extract_parameters(self):
        """Extract global parameters."""
        for i in range(self._model.getNumParameters()):
            param = self._model.getParameter(i)
            if param.isSetValue():
                self.model_info.parameters[param.getId()] = param.getValue()

    def _extract_reactions(self):
        """Extract reactions with their kinetic laws."""
        for i in range(self._model.getNumReactions()):
            rxn = self._model.getReaction(i)
            reaction = Reaction(
                id=rxn.getId(),
                name=rxn.getName() or rxn.getId(),
                reversible=rxn.getReversible(),
                fast=rxn.getFast()
            )

            for j in range(rxn.getNumReactants()):
                ref = rxn.getReactant(j)
                reaction.reactants[ref.getSpecies()] = ref.getStoichiometry()

            for j in range(rxn.getNumProducts()):
                ref = rxn.getProduct(j)
                reaction.products[ref.getSpecies()] = ref.getStoichiometry()

            if rxn.isSetKineticLaw():
                kl = rxn.getKineticLaw()
                if kl.isSetMath():
                    reaction.kinetic_law = self._math_to_string(kl.getMath())
                for j in range(kl.getNumParameters()):
                    p = kl.getParameter(j)
                    if p.isSetValue():
                        reaction.parameters[p.getId()] = p.getValue()

            self.model_info.reactions[rxn.getId()] = reaction

    def _math_to_string(self, math_ast) -> str:
        """Convert MathML AST to a readable string expression."""
        return libsbml.formulaToString(math_ast)

    def get_species_ids(self) -> List[str]:
        """Get ordered list of species IDs."""
        return list(self.model_info.species.keys())

    def get_reaction_ids(self) -> List[str]:
        """Get ordered list of reaction IDs."""
        return list(self.model_info.reactions.keys())

    def get_initial_conditions(self) -> Dict[str, float]:
        """Get initial conditions for all species."""
        ics = {}
        for sp_id, sp in self.model_info.species.items():
            if sp.has_only_substance_units:
                ics[sp_id] = sp.initial_amount
            else:
                ics[sp_id] = sp.initial_concentration
        return ics

    def build_stoichiometry_matrix(self) -> Tuple[np.ndarray, List[str], List[str]]:
        """
        Build the stoichiometry matrix S.
        S[i,j] = net stoichiometry of species i in reaction j.
        Returns: (matrix, species_ids, reaction_ids)
        """
        species_ids = self.get_species_ids()
        reaction_ids = self.get_reaction_ids()

        n_species = len(species_ids)
        n_reactions = len(reaction_ids)

        S = np.zeros((n_species, n_reactions))

        for j, rxn_id in enumerate(reaction_ids):
            rxn = self.model_info.reactions[rxn_id]
            for sp_id, stoich in rxn.reactants.items():
                if sp_id in species_ids:
                    i = species_ids.index(sp_id)
                    S[i, j] -= stoich
            for sp_id, stoich in rxn.products.items():
                if sp_id in species_ids:
                    i = species_ids.index(sp_id)
                    S[i, j] += stoich

        return S, species_ids, reaction_ids

    def to_dict(self) -> dict:
        """Convert parsed model to a dictionary."""
        return {
            "species": {
                sid: {
                    "id": s.id,
                    "name": s.name,
                    "compartment": s.compartment,
                    "initial_amount": s.initial_amount,
                    "initial_concentration": s.initial_concentration,
                    "constant": s.constant,
                    "boundary_condition": s.boundary_condition
                }
                for sid, s in self.model_info.species.items()
            },
            "reactions": {
                rid: {
                    "id": r.id,
                    "name": r.name,
                    "reactants": r.reactants,
                    "products": r.products,
                    "kinetic_law": r.kinetic_law,
                    "parameters": r.parameters,
                    "reversible": r.reversible
                }
                for rid, r in self.model_info.reactions.items()
            },
            "parameters": self.model_info.parameters,
            "compartments": self.model_info.compartments,
            "time_unit": self.model_info.time_unit,
            "substance_unit": self.model_info.substance_unit
        }


def parse_sbml_file(filepath: str) -> dict:
    """Convenience function to parse an SBML file."""
    parser = SBMLParser()
    parser.parse_file(filepath)
    return parser.to_dict()


def parse_sbml_string(sbml_string: str) -> dict:
    """Convenience function to parse an SBML string."""
    parser = SBMLParser()
    parser.parse_string(sbml_string)
    return parser.to_dict()
