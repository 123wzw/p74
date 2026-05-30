"""
Database Models
SQLAlchemy ORM models for the SynBio Platform database.
"""

from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import json

db = SQLAlchemy()


class Part(db.Model):
    """Biological part library entry."""
    __tablename__ = "parts"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(255), nullable=False, unique=True)
    type = db.Column(db.String(50), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    sequence = db.Column(db.Text, nullable=False)
    length = db.Column(db.Integer, nullable=False)
    description = db.Column(db.Text)
    gc_content = db.Column(db.Float)
    melting_temp = db.Column(db.Float)
    restriction_sites = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    circuit_parts = db.relationship("CircuitPart", back_populates="part", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "type": self.type,
            "category": self.category,
            "sequence": self.sequence,
            "length": self.length,
            "description": self.description,
            "gc_content": self.gc_content,
            "melting_temp": self.melting_temp,
            "restriction_sites": json.loads(self.restriction_sites) if self.restriction_sites else [],
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class CircuitDesign(db.Model):
    """Genetic circuit design entry."""
    __tablename__ = "circuit_designs"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(255), nullable=False)
    description = db.Column(db.Text)
    author = db.Column(db.String(255))
    status = db.Column(db.String(20), default="draft")
    sbml_content = db.Column(db.Text)
    parts_config = db.Column(db.Text)
    simulation_params = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    circuit_parts = db.relationship("CircuitPart", back_populates="circuit", cascade="all, delete-orphan")
    simulations = db.relationship("SimulationResult", back_populates="circuit", cascade="all, delete-orphan")
    opentrons_jobs = db.relationship("OpentronsJob", back_populates="circuit", cascade="all, delete-orphan")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "author": self.author,
            "status": self.status,
            "sbml_content": self.sbml_content,
            "parts_config": json.loads(self.parts_config) if self.parts_config else [],
            "simulation_params": json.loads(self.simulation_params) if self.simulation_params else {},
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class CircuitPart(db.Model):
    """Many-to-many relationship between circuits and parts."""
    __tablename__ = "circuit_parts"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    circuit_id = db.Column(db.Integer, db.ForeignKey("circuit_designs.id"), nullable=False)
    part_id = db.Column(db.Integer, db.ForeignKey("parts.id"), nullable=False)
    position = db.Column(db.Integer, nullable=False)
    orientation = db.Column(db.String(10), default="forward")
    metadata = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    circuit = db.relationship("CircuitDesign", back_populates="circuit_parts")
    part = db.relationship("Part", back_populates="circuit_parts")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "circuit_id": self.circuit_id,
            "part_id": self.part_id,
            "position": self.position,
            "orientation": self.orientation,
            "metadata": json.loads(self.metadata) if self.metadata else {},
            "part": self.part.to_dict() if self.part else None,
        }


class SimulationResult(db.Model):
    """Simulation result storage."""
    __tablename__ = "simulation_results"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    circuit_id = db.Column(db.Integer, db.ForeignKey("circuit_designs.id"), nullable=False)
    status = db.Column(db.String(20), default="pending")
    time_series = db.Column(db.Text)
    species_data = db.Column(db.Text)
    parameters = db.Column(db.Text)
    error_message = db.Column(db.Text)
    started_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    circuit = db.relationship("CircuitDesign", back_populates="simulations")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "circuit_id": self.circuit_id,
            "status": self.status,
            "time_series": json.loads(self.time_series) if self.time_series else [],
            "species_data": json.loads(self.species_data) if self.species_data else {},
            "parameters": json.loads(self.parameters) if self.parameters else {},
            "error_message": self.error_message,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class OpentronsJob(db.Model):
    """Opentrons robot job queue."""
    __tablename__ = "opentrons_jobs"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    circuit_id = db.Column(db.Integer, db.ForeignKey("circuit_designs.id"), nullable=False)
    job_name = db.Column(db.String(255), nullable=False)
    protocol_file = db.Column(db.Text)
    job_status = db.Column(db.String(20), default="pending")
    robot_id = db.Column(db.String(255))
    submitted_at = db.Column(db.DateTime, nullable=True)
    completed_at = db.Column(db.DateTime, nullable=True)
    result_data = db.Column(db.Text)
    error_message = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    circuit = db.relationship("CircuitDesign", back_populates="opentrons_jobs")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "circuit_id": self.circuit_id,
            "job_name": self.job_name,
            "protocol_file": self.protocol_file,
            "job_status": self.job_status,
            "robot_id": self.robot_id,
            "submitted_at": self.submitted_at.isoformat() if self.submitted_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "result_data": json.loads(self.result_data) if self.result_data else {},
            "error_message": self.error_message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Enzyme(db.Model):
    """Restriction enzyme library."""
    __tablename__ = "enzymes"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(50), nullable=False, unique=True)
    recognition_seq = db.Column(db.String(20), nullable=False)
    cut_site = db.Column(db.String(20))
    methyl_sensitive = db.Column(db.Boolean, default=False)
    heat_inactivation = db.Column(db.String(50))
    buffer_optimal = db.Column(db.String(50))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "recognition_seq": self.recognition_seq,
            "cut_site": self.cut_site,
            "methyl_sensitive": self.methyl_sensitive,
            "heat_inactivation": self.heat_inactivation,
            "buffer_optimal": self.buffer_optimal,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class OptimizationHistory(db.Model):
    """RL parameter optimization history."""
    __tablename__ = "optimization_history"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    circuit_id = db.Column(db.Integer, db.ForeignKey("circuit_designs.id"), nullable=True)
    target_species = db.Column(db.String(100), nullable=False)
    target_value = db.Column(db.Float, nullable=False)
    best_parameters = db.Column(db.Text)
    best_expression = db.Column(db.Float)
    convergence_history = db.Column(db.Text)
    method = db.Column(db.String(20), default="ppo")
    episodes = db.Column(db.Integer, default=0)
    success = db.Column(db.Boolean, default=False)
    message = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    circuit = db.relationship("CircuitDesign")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "circuit_id": self.circuit_id,
            "target_species": self.target_species,
            "target_value": self.target_value,
            "best_parameters": json.loads(self.best_parameters) if self.best_parameters else {},
            "best_expression": self.best_expression,
            "convergence_history": json.loads(self.convergence_history) if self.convergence_history else [],
            "method": self.method,
            "episodes": self.episodes,
            "success": self.success,
            "message": self.message,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class PlateLayout(db.Model):
    """Custom plate layout for Opentrons protocols."""
    __tablename__ = "plate_layouts"

    id = db.Column(db.Integer, primary_key=True, autoincrement=True)
    name = db.Column(db.String(255), nullable=False)
    plate_type = db.Column(db.String(50), default="96_wellplate")
    layout_data = db.Column(db.Text, nullable=False)
    protocol_type = db.Column(db.String(50), default="assembly")
    description = db.Column(db.Text)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "plate_type": self.plate_type,
            "layout_data": json.loads(self.layout_data) if self.layout_data else {},
            "protocol_type": self.protocol_type,
            "description": self.description,
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }
