"""
SynBio Platform - Flask Application Entry Point
Main Flask application with all API routes.
"""

import os
import json
from flask import Flask, request, jsonify, send_file
from flask_cors import CORS
from datetime import datetime

from models.db_models import db, Part, CircuitDesign, CircuitPart, SimulationResult, OpentronsJob, Enzyme, OptimizationHistory, PlateLayout
from core.sbml_parser import SBMLParser, parse_sbml_file, parse_sbml_string
from core.sbml_builder import SBMLBuilder, build_sbml_from_circuit, create_toggle_switch_sbml, create_repressilator_sbml
from core.ode_simulator import ODESimulator, SimulationConfig, simulate_circuit, get_steady_states
from core.enzyme_checker import EnzymeChecker, COMMON_ENZYMES
from core.opentrons_integration import OpentronsProtocolGenerator, OpentronsAPIClient
from core.rl_optimizer import CircuitOptimizer, OptimizationConfig, optimize_circuit_parameters, get_default_parameter_bounds


def create_app():
    """Create and configure the Flask application."""
    app = Flask(__name__)
    CORS(app)

    app.config["SQLALCHEMY_DATABASE_URI"] = os.environ.get(
        "DATABASE_URL",
        "mysql+pymysql://root:password@localhost:3306/synbio_db"
    )
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024 * 1024

    db.init_app(app)

    with app.app_context():
        db.create_all()

    @app.route("/api/health", methods=["GET"])
    def health_check():
        return jsonify({"status": "healthy", "timestamp": datetime.utcnow().isoformat()})

    # ============================================
    # Parts Library API
    # ============================================

    @app.route("/api/parts", methods=["GET"])
    def list_parts():
        part_type = request.args.get("type")
        category = request.args.get("category")
        search = request.args.get("search", "")

        query = Part.query
        if part_type:
            query = query.filter(Part.type == part_type)
        if category:
            query = query.filter(Part.category == category)
        if search:
            query = query.filter(Part.name.contains(search) | Part.description.contains(search))

        parts = query.all()
        return jsonify([p.to_dict() for p in parts])

    @app.route("/api/parts/<int:part_id>", methods=["GET"])
    def get_part(part_id):
        part = Part.query.get_or_404(part_id)
        return jsonify(part.to_dict())

    @app.route("/api/parts", methods=["POST"])
    def create_part():
        data = request.get_json()
        part = Part(
            name=data["name"],
            type=data["type"],
            category=data.get("category", "uncategorized"),
            sequence=data["sequence"],
            length=len(data["sequence"]),
            description=data.get("description", ""),
            gc_content=data.get("gc_content"),
            melting_temp=data.get("melting_temp"),
            restriction_sites=json.dumps(data.get("restriction_sites", [])),
        )
        db.session.add(part)
        db.session.commit()
        return jsonify(part.to_dict()), 201

    @app.route("/api/parts/<int:part_id>", methods=["PUT"])
    def update_part(part_id):
        part = Part.query.get_or_404(part_id)
        data = request.get_json()
        for key in ["name", "type", "category", "sequence", "description", "gc_content", "melting_temp"]:
            if key in data:
                setattr(part, key, data[key])
        if "sequence" in data:
            part.length = len(data["sequence"])
        if "restriction_sites" in data:
            part.restriction_sites = json.dumps(data["restriction_sites"])
        db.session.commit()
        return jsonify(part.to_dict())

    @app.route("/api/parts/<int:part_id>", methods=["DELETE"])
    def delete_part(part_id):
        part = Part.query.get_or_404(part_id)
        db.session.delete(part)
        db.session.commit()
        return jsonify({"message": "Part deleted"}), 200

    @app.route("/api/parts/types", methods=["GET"])
    def list_part_types():
        types = db.session.query(Part.type).distinct().all()
        categories = db.session.query(Part.category).distinct().all()
        return jsonify({
            "types": [t[0] for t in types],
            "categories": [c[0] for c in categories],
        })

    # ============================================
    # Circuit Designs API
    # ============================================

    @app.route("/api/circuits", methods=["GET"])
    def list_circuits():
        status = request.args.get("status")
        author = request.args.get("author")
        search = request.args.get("search", "")

        query = CircuitDesign.query
        if status:
            query = query.filter(CircuitDesign.status == status)
        if author:
            query = query.filter(CircuitDesign.author == author)
        if search:
            query = query.filter(CircuitDesign.name.contains(search) | CircuitDesign.description.contains(search))

        circuits = query.all()
        return jsonify([c.to_dict() for c in circuits])

    @app.route("/api/circuits/<int:circuit_id>", methods=["GET"])
    def get_circuit(circuit_id):
        circuit = CircuitDesign.query.get_or_404(circuit_id)
        return jsonify(circuit.to_dict())

    @app.route("/api/circuits", methods=["POST"])
    def create_circuit():
        data = request.get_json()
        circuit = CircuitDesign(
            name=data["name"],
            description=data.get("description", ""),
            author=data.get("author", ""),
            status=data.get("status", "draft"),
            parts_config=json.dumps(data.get("parts_config", [])),
            simulation_params=json.dumps(data.get("simulation_params", {})),
        )
        db.session.add(circuit)
        db.session.flush()

        if "parts" in data:
            for i, part_data in enumerate(data["parts"]):
                circuit_part = CircuitPart(
                    circuit_id=circuit.id,
                    part_id=part_data.get("part_id"),
                    position=i,
                    orientation=part_data.get("orientation", "forward"),
                    metadata=json.dumps(part_data.get("metadata", {})),
                )
                db.session.add(circuit_part)

        db.session.commit()
        return jsonify(circuit.to_dict()), 201

    @app.route("/api/circuits/<int:circuit_id>", methods=["PUT"])
    def update_circuit(circuit_id):
        circuit = CircuitDesign.query.get_or_404(circuit_id)
        data = request.get_json()
        for key in ["name", "description", "author", "status", "sbml_content"]:
            if key in data:
                setattr(circuit, key, data[key])
        if "parts_config" in data:
            circuit.parts_config = json.dumps(data["parts_config"])
        if "simulation_params" in data:
            circuit.simulation_params = json.dumps(data["simulation_params"])
        db.session.commit()
        return jsonify(circuit.to_dict())

    @app.route("/api/circuits/<int:circuit_id>", methods=["DELETE"])
    def delete_circuit(circuit_id):
        circuit = CircuitDesign.query.get_or_404(circuit_id)
        db.session.delete(circuit)
        db.session.commit()
        return jsonify({"message": "Circuit deleted"}), 200

    @app.route("/api/circuits/<int:circuit_id>/parts", methods=["GET"])
    def get_circuit_parts(circuit_id):
        parts = CircuitPart.query.filter_by(circuit_id=circuit_id).order_by(CircuitPart.position).all()
        return jsonify([cp.to_dict() for cp in parts])

    @app.route("/api/circuits/<int:circuit_id>/parts", methods=["POST"])
    def add_circuit_part(circuit_id):
        data = request.get_json()
        circuit_part = CircuitPart(
            circuit_id=circuit_id,
            part_id=data["part_id"],
            position=data.get("position", 0),
            orientation=data.get("orientation", "forward"),
            metadata=json.dumps(data.get("metadata", {})),
        )
        db.session.add(circuit_part)
        db.session.commit()
        return jsonify(circuit_part.to_dict()), 201

    # ============================================
    # SBML API
    # ============================================

    @app.route("/api/sbml/parse", methods=["POST"])
    def parse_sbml():
        data = request.get_json()
        sbml_string = data.get("sbml_string", "")
        try:
            parser = SBMLParser()
            model_info = parser.parse_string(sbml_string)
            return jsonify({
                "success": True,
                "model": parser.to_dict(),
                "species_ids": parser.get_species_ids(),
                "reaction_ids": parser.get_reaction_ids(),
                "stoichiometry_matrix": parser.build_stoichiometry_matrix()[0].tolist(),
            })
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 400

    @app.route("/api/sbml/build", methods=["POST"])
    def build_sbml():
        data = request.get_json()
        try:
            sbml_content = build_sbml_from_circuit(data)
            return jsonify({"success": True, "sbml": sbml_content})
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 400

    @app.route("/api/sbml/examples/toggle-switch", methods=["GET"])
    def get_toggle_switch_sbml():
        try:
            sbml = create_toggle_switch_sbml()
            return jsonify({"success": True, "sbml": sbml})
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 400

    @app.route("/api/sbml/examples/repressilator", methods=["GET"])
    def get_repressilator_sbml():
        try:
            sbml = create_repressilator_sbml()
            return jsonify({"success": True, "sbml": sbml})
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 400

    # ============================================
    # Simulation API
    # ============================================

    @app.route("/api/simulate", methods=["POST"])
    def run_simulation():
        data = request.get_json()
        circuit_structure = data.get("circuit_structure", {})
        initial_conditions = data.get("initial_conditions", {})
        parameters = data.get("parameters")
        config_data = data.get("config", {})

        try:
            config = SimulationConfig(
                t_start=config_data.get("t_start", 0.0),
                t_end=config_data.get("t_end", 100.0),
                t_points=config_data.get("t_points", 1000),
                method=config_data.get("method", "LSODA"),
                rtol=config_data.get("rtol", 1e-6),
                atol=config_data.get("atol", 1e-9),
            )

            result = simulate_circuit(
                circuit_structure=circuit_structure,
                initial_conditions=initial_conditions,
                parameters=parameters,
                config=config,
            )

            sim_record = SimulationResult(
                circuit_id=data.get("circuit_id"),
                status="completed" if result.success else "failed",
                time_series=json.dumps(result.time_points.tolist()),
                species_data=json.dumps({
                    k: v.tolist() for k, v in result.species_trajectories.items()
                }),
                parameters=json.dumps({
                    "t_start": config.t_start,
                    "t_end": config.t_end,
                    "t_points": config.t_points,
                    "method": config.method,
                }),
                error_message=result.message if not result.success else None,
                started_at=datetime.utcnow(),
                completed_at=datetime.utcnow(),
            )
            db.session.add(sim_record)
            db.session.commit()

            return jsonify({
                "success": result.success,
                "message": result.message,
                "time_points": result.time_points.tolist(),
                "species_trajectories": {
                    k: v.tolist() for k, v in result.species_trajectories.items()
                },
                "species_ids": result.species_ids,
                "computation_time": result.computation_time,
            })

        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 400

    @app.route("/api/simulate/steady-state", methods=["POST"])
    def run_steady_state():
        data = request.get_json()
        try:
            steady_states = get_steady_states(
                circuit_structure=data.get("circuit_structure", {}),
                initial_conditions=data.get("initial_conditions", {}),
                parameters=data.get("parameters"),
                max_time=data.get("max_time", 1000.0),
            )
            return jsonify({"success": True, "steady_states": steady_states})
        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 400

    @app.route("/api/simulate/parameter-scan", methods=["POST"])
    def parameter_scan():
        data = request.get_json()
        try:
            simulator = ODESimulator()
            simulator.build_standard_circuit_ode(
                data.get("circuit_structure", {}),
                data.get("parameters"),
            )
            param_name = data["param_name"]
            param_values = data["param_values"]

            results = simulator.parameter_scan(
                param_name=param_name,
                param_values=param_values,
                initial_conditions=data.get("initial_conditions", {}),
            )

            scan_results = {}
            for val, result in results.items():
                scan_results[str(val)] = {
                    "success": result.success,
                    "trajectories": {
                        k: v.tolist() for k, v in result.species_trajectories.items()
                    },
                    "time_points": result.time_points.tolist(),
                }

            return jsonify({
                "success": True,
                "param_name": param_name,
                "param_values": param_values,
                "results": scan_results,
            })

        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 400

    @app.route("/api/simulations", methods=["GET"])
    def list_simulations():
        circuit_id = request.args.get("circuit_id")
        query = SimulationResult.query
        if circuit_id:
            query = query.filter_by(circuit_id=circuit_id)
        sims = query.order_by(SimulationResult.created_at.desc()).all()
        return jsonify([s.to_dict() for s in sims])

    @app.route("/api/simulations/<int:sim_id>", methods=["GET"])
    def get_simulation(sim_id):
        sim = SimulationResult.query.get_or_404(sim_id)
        return jsonify(sim.to_dict())

    # ============================================
    # Enzyme Checker API
    # ============================================

    @app.route("/api/enzyme-check", methods=["POST"])
    def check_enzymes():
        data = request.get_json()
        try:
            checker = EnzymeChecker()
            result = checker.check_sequence(
                sequence=data["sequence"],
                sequence_id=data.get("sequence_id", "unknown"),
                enzymes_to_check=data.get("enzymes_to_check"),
                forbidden_sites=data.get("forbidden_sites"),
            )
            return jsonify(result.to_dict())
        except Exception as e:
            return jsonify({"error": str(e)}), 400

    @app.route("/api/enzyme-check/batch", methods=["POST"])
    def batch_check_enzymes():
        data = request.get_json()
        try:
            checker = EnzymeChecker()
            results = checker.batch_check(
                sequences=data.get("sequences", {}),
                enzymes_to_check=data.get("enzymes_to_check"),
                forbidden_sites=data.get("forbidden_sites"),
            )
            report = checker.generate_report(
                results,
                output_format=data.get("output_format", "json"),
            )
            return jsonify({
                "results": [r.to_dict() for r in results],
                "report": report,
                "has_conflicts": any(r.has_conflict for r in results),
            })
        except Exception as e:
            return jsonify({"error": str(e)}), 400

    @app.route("/api/enzymes", methods=["GET"])
    def list_enzymes():
        enzymes = Enzyme.query.all()
        return jsonify([e.to_dict() for e in enzymes])

    @app.route("/api/enzymes/common", methods=["GET"])
    def get_common_enzymes():
        return jsonify({
            name: {
                "name": info.name,
                "recognition_seq": info.recognition_seq,
                "cut_site": info.cut_site,
                "methyl_sensitive": info.methyl_sensitive,
            }
            for name, info in COMMON_ENZYMES.items()
        })

    # ============================================
    # Opentrons API
    # ============================================

    @app.route("/api/opentrons/generate-protocol", methods=["POST"])
    def generate_opentrons_protocol():
        data = request.get_json()
        try:
            generator = OpentronsProtocolGenerator()
            protocol_type = data.get("protocol_type", "assembly")

            if protocol_type == "assembly":
                protocol = generator.generate_circuit_assembly_protocol(
                    circuit_design=data.get("circuit_design", {}),
                    parts_volumes=data.get("parts_volumes"),
                    master_mix_volume=data.get("master_mix_volume", 10.0),
                    total_reaction_volume=data.get("total_reaction_volume", 20.0),
                )
            elif protocol_type == "transformation":
                protocol = generator.generate_transformation_protocol(
                    circuit_design=data.get("circuit_design", {}),
                    dna_volume=data.get("dna_volume", 5.0),
                    cell_volume=data.get("cell_volume", 50.0),
                    recovery_volume=data.get("recovery_volume", 200.0),
                )
            elif protocol_type == "golden_gate":
                protocol = generator.generate_golden_gate_protocol(
                    parts=data.get("parts", []),
                    destination_wells=data.get("destination_wells"),
                    total_volume=data.get("total_volume", 20.0),
                )
            else:
                return jsonify({"error": f"Unknown protocol type: {protocol_type}"}), 400

            job = OpentronsJob(
                circuit_id=data.get("circuit_id"),
                job_name=data.get("job_name", f"{protocol_type}_protocol"),
                protocol_file=protocol,
                job_status="generated",
            )
            db.session.add(job)
            db.session.commit()

            return jsonify({
                "success": True,
                "protocol": protocol,
                "job_id": job.id,
            })

        except Exception as e:
            return jsonify({"success": False, "error": str(e)}), 400

    @app.route("/api/opentrons/generate-custom", methods=["POST"])
    def generate_custom_protocol():
        data = request.get_json()
        try:
            generator = OpentronsProtocolGenerator()
            layout_data = data.get("layout_data", {})

            protocol = generator.generate_custom_layout_protocol(
                layout_data=layout_data,
                circuit_design=data.get("circuit_design", {}),
                parts_volumes=data.get("parts_volumes"),
                protocol_type=data.get("protocol_type", "assembly"),
            )

            job = OpentronsJob(
                circuit_id=data.get("circuit_id"),
                job_name=data.get("job_name", "custom_layout_protocol"),
                protocol_file=protocol,
                job_status="generated",
            )
            db.session.add(job)
            db.session.commit()

            return jsonify({
                "success": True,
                "protocol": protocol,
                "job_id": job.id,
            })

        except Exception as e:
            import traceback
            return jsonify({"success": False, "error": str(e), "traceback": traceback.format_exc()}), 400

    @app.route("/api/opentrons/jobs", methods=["GET"])
    def list_opentrons_jobs():
        status = request.args.get("status")
        query = OpentronsJob.query
        if status:
            query = query.filter_by(job_status=status)
        jobs = query.order_by(OpentronsJob.created_at.desc()).all()
        return jsonify([j.to_dict() for j in jobs])

    @app.route("/api/opentrons/jobs/<int:job_id>", methods=["GET"])
    def get_opentrons_job(job_id):
        job = OpentronsJob.query.get_or_404(job_id)
        return jsonify(job.to_dict())

    @app.route("/api/opentrons/jobs/<int:job_id>/download", methods=["GET"])
    def download_protocol(job_id):
        job = OpentronsJob.query.get_or_404(job_id)
        from flask import Response
        return Response(
            job.protocol_file,
            mimetype="text/x-python",
            headers={"Content-Disposition": f"attachment; filename={job.job_name}.py"}
        )

    @app.route("/api/opentrons/robot/health", methods=["POST"])
    def check_robot_health():
        data = request.get_json()
        try:
            client = OpentronsAPIClient(
                robot_ip=data["robot_ip"],
                api_key=data.get("api_key", ""),
                port=data.get("port", 31950),
            )
            health = client.get_health()
            return jsonify(health)
        except Exception as e:
            return jsonify({"error": str(e)}), 400

    @app.route("/api/opentrons/robot/upload", methods=["POST"])
    def upload_to_robot():
        data = request.get_json()
        try:
            client = OpentronsAPIClient(
                robot_ip=data["robot_ip"],
                api_key=data.get("api_key", ""),
                port=data.get("port", 31950),
            )
            import tempfile
            with tempfile.NamedTemporaryFile(mode="w", suffix=".py", delete=False) as f:
                f.write(data.get("protocol", ""))
                temp_path = f.name

            result = client.upload_protocol(temp_path)
            os.unlink(temp_path)
            return jsonify(result)
        except Exception as e:
            return jsonify({"error": str(e)}), 400

    @app.route("/api/opentrons/robot/run", methods=["POST"])
    def run_on_robot():
        data = request.get_json()
        try:
            client = OpentronsAPIClient(
                robot_ip=data["robot_ip"],
                api_key=data.get("api_key", ""),
                port=data.get("port", 31950),
            )
            result = client.run_protocol(data["protocol_id"])
            return jsonify(result)
        except Exception as e:
            return jsonify({"error": str(e)}), 400

    # ============================================
    # RL Optimization API
    # ============================================

    @app.route("/api/optimize", methods=["POST"])
    def run_optimization():
        data = request.get_json()
        try:
            circuit_structure = data.get("circuit_structure", {})
            target_species = data["target_species"]
            target_value = float(data["target_value"])
            method = data.get("method", "ppo")

            parameter_bounds = data.get("parameter_bounds")
            if not parameter_bounds:
                from core.rl_optimizer import get_default_parameter_bounds
                bounds = get_default_parameter_bounds(circuit_structure)
                parameter_bounds = [
                    {"name": b.name, "lower": b.lower, "upper": b.upper,
                     "log_scale": b.log_scale, "initial_value": b.initial_value}
                    for b in bounds
                ]

            config_data = data.get("config", {})
            opt_config = OptimizationConfig(
                target_species=target_species,
                target_value=target_value,
                tolerance=config_data.get("tolerance", 0.05),
                max_episodes=config_data.get("max_episodes", 300),
                max_steps_per_episode=config_data.get("max_steps_per_episode", 40),
                learning_rate=config_data.get("learning_rate", 3e-4),
                simulation_t_end=config_data.get("simulation_t_end", 100.0),
            )

            result = optimize_circuit_parameters(
                circuit_structure=circuit_structure,
                target_species=target_species,
                target_value=target_value,
                parameter_bounds=parameter_bounds,
                config=vars(opt_config),
                method=method,
            )

            record = OptimizationHistory(
                circuit_id=data.get("circuit_id"),
                target_species=target_species,
                target_value=target_value,
                best_parameters=json.dumps(result.best_parameters),
                best_expression=result.best_expression,
                convergence_history=json.dumps(result.convergence_history[-100:]),
                method=method,
                episodes=result.total_episodes,
                success=result.success,
                message=result.message,
            )
            db.session.add(record)
            db.session.commit()

            return jsonify({
                "success": True,
                "optimization": result.to_dict(),
                "history_id": record.id,
            })

        except Exception as e:
            import traceback
            return jsonify({"success": False, "error": str(e), "traceback": traceback.format_exc()}), 400

    @app.route("/api/optimize/history", methods=["GET"])
    def list_optimization_history():
        circuit_id = request.args.get("circuit_id")
        query = OptimizationHistory.query
        if circuit_id:
            query = query.filter_by(circuit_id=circuit_id)
        history = query.order_by(OptimizationHistory.created_at.desc()).limit(50).all()
        return jsonify([h.to_dict() for h in history])

    @app.route("/api/optimize/history/<int:history_id>", methods=["GET"])
    def get_optimization_history(history_id):
        record = OptimizationHistory.query.get_or_404(history_id)
        return jsonify(record.to_dict())

    @app.route("/api/optimize/default-bounds", methods=["POST"])
    def get_default_bounds():
        data = request.get_json()
        circuit_structure = data.get("circuit_structure", {})
        bounds = get_default_parameter_bounds(circuit_structure)
        return jsonify({
            "bounds": [
                {
                    "name": b.name,
                    "lower": b.lower,
                    "upper": b.upper,
                    "log_scale": b.log_scale,
                    "initial_value": b.initial_value,
                }
                for b in bounds
            ]
        })

    # ============================================
    # Plate Layout API
    # ============================================

    @app.route("/api/plate-layouts", methods=["GET"])
    def list_plate_layouts():
        layouts = PlateLayout.query.order_by(PlateLayout.created_at.desc()).all()
        return jsonify([l.to_dict() for l in layouts])

    @app.route("/api/plate-layouts/<int:layout_id>", methods=["GET"])
    def get_plate_layout(layout_id):
        layout = PlateLayout.query.get_or_404(layout_id)
        return jsonify(layout.to_dict())

    @app.route("/api/plate-layouts", methods=["POST"])
    def create_plate_layout():
        data = request.get_json()
        layout = PlateLayout(
            name=data["name"],
            plate_type=data.get("plate_type", "96_wellplate"),
            layout_data=json.dumps(data.get("layout_data", {})),
            protocol_type=data.get("protocol_type", "assembly"),
            description=data.get("description", ""),
        )
        db.session.add(layout)
        db.session.commit()
        return jsonify(layout.to_dict()), 201

    @app.route("/api/plate-layouts/<int:layout_id>", methods=["PUT"])
    def update_plate_layout(layout_id):
        layout = PlateLayout.query.get_or_404(layout_id)
        data = request.get_json()
        if "name" in data:
            layout.name = data["name"]
        if "layout_data" in data:
            layout.layout_data = json.dumps(data["layout_data"])
        if "description" in data:
            layout.description = data["description"]
        db.session.commit()
        return jsonify(layout.to_dict())

    @app.route("/api/plate-layouts/<int:layout_id>", methods=["DELETE"])
    def delete_plate_layout(layout_id):
        layout = PlateLayout.query.get_or_404(layout_id)
        db.session.delete(layout)
        db.session.commit()
        return jsonify({"message": "Layout deleted"}), 200

    @app.route("/api/plate-layouts/<int:layout_id>/generate-protocol", methods=["POST"])
    def generate_protocol_from_layout(layout_id):
        data = request.get_json()
        try:
            layout = PlateLayout.query.get_or_404(layout_id)
            layout_data = json.loads(layout.layout_data) if layout.layout_data else {}

            generator = OpentronsProtocolGenerator()
            protocol = generator.generate_custom_layout_protocol(
                layout_data=layout_data,
                circuit_design=data.get("circuit_design", {}),
                parts_volumes=data.get("parts_volumes"),
                protocol_type=layout.protocol_type,
            )

            job = OpentronsJob(
                circuit_id=data.get("circuit_id"),
                job_name=f"{layout.name}_protocol",
                protocol_file=protocol,
                job_status="generated",
            )
            db.session.add(job)
            db.session.commit()

            return jsonify({
                "success": True,
                "protocol": protocol,
                "job_id": job.id,
            })

        except Exception as e:
            import traceback
            return jsonify({"success": False, "error": str(e), "traceback": traceback.format_exc()}), 400

    return app


if __name__ == "__main__":
    app = create_app()
    app.run(host="0.0.0.0", port=5000, debug=True)
