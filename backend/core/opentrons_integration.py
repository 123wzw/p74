"""
Opentrons Integration Module
Generates liquid handling protocols for Opentrons robots from genetic circuit designs.
"""

import json
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field


@dataclass
class PipetteConfig:
    left_pipette: str = "p300_single"
    right_pipette: Optional[str] = None
    tip_type: str = "opentrons_96_tiprack_300ul"


@dataclass
class LabwareConfig:
    sample_plate: str = "opentrons_24_tuberack_eppendorf_1.5ml_safelock_snapcap"
    reagent_plate: str = "opentrons_24_tuberack_eppendorf_1.5ml_safelock_snapcap"
    destination_plate: str = "nest_96_wellplate_200ul_flat"
    reservoir: str = "nest_12_reservoir_15ml"


@dataclass
class TransferStep:
    source: str
    source_well: str
    destination: str
    destination_well: str
    volume: float
    mix_before: bool = True
    mix_volume: float = 50.0
    mix_times: int = 3
    new_tip: str = "once"
    blow_out: bool = True


class OpentronsProtocolGenerator:
    """Generates Opentrons Python API protocols for liquid handling."""

    def __init__(self, pipette_config: Optional[PipetteConfig] = None):
        self.pipette_config = pipette_config or PipetteConfig()
        self.labware_config = LabwareConfig()
        self._protocol = ""
        self._transfer_steps: List[TransferStep] = []

    def generate_circuit_assembly_protocol(
        self,
        circuit_design: Dict,
        parts_volumes: Optional[Dict[str, float]] = None,
        master_mix_volume: float = 10.0,
        total_reaction_volume: float = 20.0,
        output_path: Optional[str] = None,
    ) -> str:
        """
        Generate a Golden Gate assembly protocol for a genetic circuit.

        Args:
            circuit_design: Circuit design dictionary with parts list
            parts_volumes: Dict mapping part name to volume in uL
            master_mix_volume: Volume of master mix in uL
            total_reaction_volume: Total reaction volume in uL
            output_path: Optional path to save protocol file

        Returns:
            Protocol as Python string
        """
        parts = circuit_design.get("parts", [])
        part_names = [p.get("name", f"part_{i}") for i, p in enumerate(parts)]

        if parts_volumes is None:
            parts_volumes = {name: 1.0 for name in part_names}

        self._transfer_steps = []

        destination_wells = self._get_well_positions(len(part_names) + 1)

        self._transfer_steps.append(
            TransferStep(
                source="reservoir",
                source_well="A1",
                destination="destination_plate",
                destination_well=destination_wells[0],
                volume=master_mix_volume,
                mix_before=False,
                new_tip="always",
                blow_out=True,
            )
        )

        for i, part_name in enumerate(part_names):
            vol = parts_volumes.get(part_name, 1.0)
            self._transfer_steps.append(
                TransferStep(
                    source="sample_plate",
                    source_well=destination_wells[i % 24],
                    destination="destination_plate",
                    destination_well=destination_wells[0],
                    volume=vol,
                    mix_before=True,
                    mix_volume=min(vol * 2, 50.0),
                    mix_times=3,
                    new_tip="always",
                    blow_out=True,
                )
            )

        protocol = self._build_assembly_protocol(circuit_design, part_names)

        if output_path:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(protocol)

        return protocol

    def generate_transformation_protocol(
        self,
        circuit_design: Dict,
        dna_volume: float = 5.0,
        cell_volume: float = 50.0,
        recovery_volume: float = 200.0,
        incubation_temp: float = 42.0,
        incubation_time: int = 45,
        output_path: Optional[str] = None,
    ) -> str:
        """
        Generate a bacterial transformation protocol.

        Args:
            circuit_design: Circuit design dictionary
            dna_volume: Volume of DNA in uL
            cell_volume: Volume of competent cells in uL
            recovery_volume: Volume of recovery media in uL
            incubation_temp: Heat shock temperature in °C
            incubation_time: Heat shock time in seconds
            output_path: Optional path to save protocol file

        Returns:
            Protocol as Python string
        """
        protocol = f'''"""
Transformation Protocol
Generated for circuit: {circuit_design.get("name", "unknown")}
"""
from opentrons import protocol_api

metadata = {{
    "protocolName": "Transformation Protocol",
    "author": "SynBio Platform",
    "description": "Automated transformation for circuit {circuit_design.get("name", "unknown")}",
    "apiLevel": "2.14",
}}

def run(protocol: protocol_api.ProtocolContext):
    # Labware
    sample_plate = protocol.load_labware(
        "opentrons_24_tuberack_eppendorf_1.5ml_safelock_snapcap", 1
    )
    transformation_plate = protocol.load_labware(
        "opentrons_96_aluminumblock_nest_wellplate_100ul", 2
    )
    reservoir = protocol.load_labware("nest_12_reservoir_15ml", 3)
    tiprack_300 = protocol.load_labware("opentrons_96_tiprack_300ul", 4)
    tiprack_20 = protocol.load_labware("opentrons_96_tiprack_20ul", 5)

    # Pipettes
    p300 = protocol.load_instrument("p300_single", "left", tip_racks=[tiprack_300])
    p20 = protocol.load_instrument("p20_single_gen2", "right", tip_racks=[tiprack_20])

    # Temperature module
    temp_mod = protocol.load_module("temperature module", 6)
    temp_plate = temp_mod.load_labware(
        "opentrons_96_aluminumblock_nest_wellplate_100ul"
    )

    # Thermocycler
    tc_mod = protocol.load_module("thermocyclerModuleV1")
    tc_plate = tc_mod.load_labware(
        "nest_96_wellplate_100ul_pcr_full_skirt"
    )

    # Reagents
    dna = sample_plate.wells_by_name()["A1"]
    competent_cells = sample_plate.wells_by_name()["B1"]
    recovery_media = reservoir.wells_by_name()["A1"]

    # Set temperature for ice
    temp_mod.start_set_temperature(4)

    # Add competent cells to wells
    p300.pick_up_tip()
    p300.transfer(
        {cell_volume},
        competent_cells,
        tc_plate.wells_by_name()["A1"],
        new_tip="never"
    )
    p300.drop_tip()

    # Add DNA
    p20.pick_up_tip()
    p20.transfer(
        {dna_volume},
        dna,
        tc_plate.wells_by_name()["A1"],
        mix_after=(3, 10),
        new_tip="never"
    )
    p20.drop_tip()

    # Ice incubation
    temp_mod.await_temperature(4)
    protocol.delay(minutes=30)

    # Heat shock
    tc_mod.open_lid()
    tc_mod.set_block_temperature({incubation_temp}, hold_time_seconds={incubation_time})
    tc_mod.set_block_temperature(4, hold_time_minutes=5)

    # Recovery
    p300.pick_up_tip()
    p300.transfer(
        {recovery_volume},
        recovery_media,
        tc_plate.wells_by_name()["A1"],
        mix_after=(3, 100),
        new_tip="never"
    )
    p300.drop_tip()

    tc_mod.close_lid()
    tc_mod.set_block_temperature(37, hold_time_minutes=60)
    tc_mod.deactivate_lid()
    tc_mod.deactivate_lid()
'''

        if output_path:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(protocol)

        return protocol

    def generate_golden_gate_protocol(
        self,
        parts: List[Dict],
        destination_wells: Optional[List[str]] = None,
        total_volume: float = 20.0,
        output_path: Optional[str] = None,
    ) -> str:
        """
        Generate a Golden Gate assembly protocol.

        Args:
            parts: List of part dictionaries with names and sequences
            destination_wells: List of well positions for assembly reactions
            total_volume: Total reaction volume in uL
            output_path: Optional path to save protocol file

        Returns:
            Protocol as Python string
        """
        if destination_wells is None:
            destination_wells = ["A1", "A2", "A3", "B1", "B2", "B3"]

        num_reactions = min(len(destination_wells), len(parts))

        protocol = f'''"""
Golden Gate Assembly Protocol
Generated for {num_reactions} reactions
"""
from opentrons import protocol_api

metadata = {{
    "protocolName": "Golden Gate Assembly",
    "author": "SynBio Platform",
    "apiLevel": "2.14",
}}

def run(protocol: protocol_api.ProtocolContext):
    # Labware
    parts_plate = protocol.load_labware(
        "opentrons_24_tuberack_eppendorf_1.5ml_safelock_snapcap", 1
    )
    destination_plate = protocol.load_labware(
        "nest_96_wellplate_200ul_flat", 2
    )
    reagent_plate = protocol.load_labware(
        "opentrons_24_tuberack_eppendorf_1.5ml_safelock_snapcap", 3
    )
    tiprack_20 = protocol.load_labware("opentrons_96_tiprack_20ul", 4)

    # Pipette
    p20 = protocol.load_instrument("p20_single_gen2", "left", tip_racks=[tiprack_20])

    # Thermocycler
    tc_mod = protocol.load_module("thermocyclerModuleV1")
    tc_plate = tc_mod.load_labware(
        "nest_96_wellplate_100ul_pcr_full_skirt"
    )

    # Reagents
    master_mix = reagent_plate.wells_by_name()["A1"]
    bsa_iis = reagent_plate.wells_by_name()["B1"]
    ligase = reagent_plate.wells_by_name()["C1"]

    # Assembly setup
    dest_wells = {destination_wells}
    parts_wells = {
'''
        for i in range(min(24, len(parts))):
            well = self._index_to_well(i)
            protocol += f'        "part_{i+1}": parts_plate.wells_by_name()["{well}"],\n'

        protocol += '''    }

    # Add master mix to all wells
    for well_name in dest_wells:
        p20.pick_up_tip()
        p20.transfer(
            10,
            master_mix,
            tc_plate.wells_by_name()[well_name],
            new_tip="never"
        )
        p20.drop_tip()

    # Add BsaI + T4 Ligase
    for well_name in dest_wells:
        p20.pick_up_tip()
        p20.transfer(
            1,
            bsa_iis,
            tc_plate.wells_by_name()[well_name],
            mix_after=(3, 5),
            new_tip="never"
        )
        p20.drop_tip()

    # Add parts and run Golden Gate cycle
    tc_mod.open_lid()

    cycles = [
        (37, 300),  # 37°C for 5 min
        (16, 300),  # 16°C for 5 min
    ]

    for cycle_temp, cycle_time in cycles * 30:
        tc_mod.set_block_temperature(cycle_temp, hold_time_seconds=cycle_time)

    tc_mod.set_block_temperature(50, hold_time_seconds=300)
    tc_mod.set_block_temperature(80, hold_time_seconds=600)
    tc_mod.deactivate_lid()
    tc_mod.deactivate_lid()
    tc_mod.close_lid()
'''

        if output_path:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(protocol)

        return protocol

    def _build_assembly_protocol(
        self, circuit_design: Dict, part_names: List[str]
    ) -> str:
        """Build the complete assembly protocol string."""
        parts_str = "\n".join(
            f'    # {name}' for name in part_names
        )

        return f'''"""
Genetic Circuit Assembly Protocol
Circuit: {circuit_design.get("name", "unknown")}
Parts: {len(part_names)}
Generated by SynBio Platform
"""
from opentrons import protocol_api

metadata = {{
    "protocolName": "Circuit Assembly - {circuit_design.get("name", "unknown")}",
    "author": "SynBio Platform",
    "description": """Automated assembly of genetic circuit with {len(part_names)} parts""",
    "apiLevel": "2.14",
}}

def run(protocol: protocol_api.ProtocolContext):
    # Labware
    sample_plate = protocol.load_labware(
        "opentrons_24_tuberack_eppendorf_1.5ml_safelock_snapcap", 1
    )
    reagent_plate = protocol.load_labware(
        "opentrons_24_tuberack_eppendorf_1.5ml_safelock_snapcap", 2
    )
    destination_plate = protocol.load_labware(
        "nest_96_wellplate_200ul_flat", 3
    )
    tiprack_20 = protocol.load_labware("opentrons_96_tiprack_20ul", 4)
    tiprack_300 = protocol.load_labware("opentrons_96_tiprack_300ul", 5)

    # Pipettes
    p20 = protocol.load_instrument("p20_single_gen2", "left", tip_racks=[tiprack_20])
    p300 = protocol.load_instrument("p300_single", "right", tip_racks=[tiprack_300])

    # Reagents
    master_mix = reagent_plate.wells_by_name()["A1"]

    # Parts
{parts_str}

    # Assembly setup
    destination_well = destination_plate.wells_by_name()["A1"]

    # Add master mix
    p20.pick_up_tip()
    p20.transfer(10, master_mix, destination_well, new_tip="never")
    p20.drop_tip()

    # Add parts sequentially
    for i in range({len(part_names)}):
        p20.pick_up_tip()
        p20.transfer(
            1,
            sample_plate.wells()[i],
            destination_well,
            mix_after=(3, 5),
            new_tip="never"
        )
        p20.drop_tip()

    protocol.comment("Assembly complete. Ready for Golden Gate reaction.")
'''

    def _get_well_positions(self, count: int) -> List[str]:
        """Generate well positions for a given number of samples."""
        positions = []
        rows = "ABCDEFGHIJKLMNOP"
        cols = 12
        for i in range(count):
            row = rows[i // cols]
            col = (i % cols) + 1
            positions.append(f"{row}{col}")
        return positions

    def _index_to_well(self, index: int) -> str:
        """Convert index to well position string."""
        rows = "ABCDEFGH"
        row = rows[index // 12]
        col = (index % 12) + 1
        return f"{row}{col}"

    def generate_custom_layout_protocol(
        self,
        layout_data: Dict,
        circuit_design: Optional[Dict] = None,
        parts_volumes: Optional[Dict[str, float]] = None,
        protocol_type: str = "assembly",
        output_path: Optional[str] = None,
    ) -> str:
        """
        Generate Opentrons protocol from custom plate layout.

        layout_data format:
        {
            "sources": {
                "well_A1": {"type": "master_mix", "name": "Master Mix", "volume": 500},
                "well_A2": {"type": "part", "name": "Promoter", "volume": 50},
                ...
            },
            "destinations": {
                "well_B1": {"type": "reaction", "name": "Reaction 1", "volume": 20},
                ...
            },
            "transfers": [
                {"source": "A2", "destination": "B1", "volume": 2},
                ...
            ]
        }
        """
        sources = layout_data.get("sources", {})
        destinations = layout_data.get("destinations", {})
        transfers = layout_data.get("transfers", [])

        if not transfers:
            transfers = []
            for src_well, src_info in sources.items():
                if src_info.get("type") == "part":
                    for dst_well in destinations:
                        transfers.append({
                            "source": src_well,
                            "destination": dst_well,
                            "volume": parts_volumes.get(src_info.get("name", ""), 2) if parts_volumes else 2
                        })

        circuit_name = circuit_design.get("name", "Custom Layout") if circuit_design else "Custom Layout"

        protocol = f'''"""
Custom Plate Layout Protocol
Generated for: {circuit_name}
Protocol Type: {protocol_type}
Sources: {len(sources)}, Destinations: {len(destinations)}, Transfers: {len(transfers)}
"""
from opentrons import protocol_api

metadata = {{
    "protocolName": "Custom Layout - {circuit_name}",
    "author": "SynBio Platform",
    "description": "Automated liquid handling with custom plate layout",
    "apiLevel": "2.14",
}}

def run(protocol: protocol_api.ProtocolContext):
    # Labware
    source_plate = protocol.load_labware(
        "nest_96_wellplate_200ul_flat", 1, "Source Plate"
    )
    destination_plate = protocol.load_labware(
        "nest_96_wellplate_200ul_flat", 2, "Destination Plate"
    )
    tiprack_20 = protocol.load_labware("opentrons_96_tiprack_20ul", 3)
    tiprack_300 = protocol.load_labware("opentrons_96_tiprack_300ul", 4)

    # Pipettes
    p20 = protocol.load_instrument("p20_single_gen2", "left", tip_racks=[tiprack_20])
    p300 = protocol.load_instrument("p300_single", "right", tip_racks=[tiprack_300])

    # Source definitions
'''

        for well, info in sources.items():
            well_clean = well.replace("well_", "")
            name = info.get("name", well)
            vol = info.get("volume", 0)
            protocol += f'    source_{well_clean} = source_plate.wells_by_name()["{well_clean}"]  # {name} ({vol}uL)\n'

        protocol += '\n    # Destination definitions\n'
        for well, info in destinations.items():
            well_clean = well.replace("well_", "")
            name = info.get("name", well)
            protocol += f'    dest_{well_clean} = destination_plate.wells_by_name()["{well_clean}"]  # {name}\n'

        protocol += '\n    # Liquid transfers\n'
        for i, transfer in enumerate(transfers):
            src = transfer.get("source", "").replace("well_", "")
            dst = transfer.get("destination", "").replace("well_", "")
            vol = float(transfer.get("volume", 10))

            if vol > 20:
                pipette_name = "p300"
            else:
                pipette_name = "p20"

            protocol += f'    # Transfer {vol}uL from {src} to {dst}\n'
            protocol += f'    {pipette_name}.pick_up_tip()\n'
            protocol += f'    {pipette_name}.transfer(\n'
            protocol += f'        {vol},\n'
            protocol += f'        source_{src},\n'
            protocol += f'        dest_{dst},\n'
            protocol += f'        mix_after=(3, min({vol} * 2, 50)),\n'
            protocol += f'        new_tip="never"\n'
            protocol += f'    )\n'
            protocol += f'    {pipette_name}.drop_tip()\n\n'

        protocol += '''    protocol.comment("Custom layout transfers complete.")'''

        if output_path:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(protocol)

        return protocol


class OpentronsAPIClient:
    """Client for interacting with Opentrons robot HTTP API."""

    def __init__(self, robot_ip: str, api_key: str = "", port: int = 31950):
        self.base_url = f"http://{robot_ip}:{port}"
        self.api_key = api_key
        self._headers = {
            "Opentrons-Version": "3",
            "Content-Type": "application/json",
        }
        if api_key:
            self._headers["Authorization"] = f"Bearer {api_key}"

    def get_health(self) -> Dict:
        """Get robot health status."""
        import requests
        try:
            resp = requests.get(f"{self.base_url}/health", headers=self._headers)
            return resp.json()
        except Exception as e:
            return {"status": "unreachable", "error": str(e)}

    def get_protocols(self) -> Dict:
        """Get list of uploaded protocols."""
        import requests
        try:
            resp = requests.get(f"{self.base_url}/protocols", headers=self._headers)
            return resp.json()
        except Exception as e:
            return {"error": str(e)}

    def upload_protocol(self, protocol_path: str) -> Dict:
        """Upload a protocol file to the robot."""
        import requests
        try:
            with open(protocol_path, "rb") as f:
                files = {"files": f}
                resp = requests.post(
                    f"{self.base_url}/protocols",
                    headers=self._headers,
                    files=files,
                )
            return resp.json()
        except Exception as e:
            return {"error": str(e)}

    def run_protocol(self, protocol_id: str) -> Dict:
        """Start running a protocol on the robot."""
        import requests
        try:
            resp = requests.post(
                f"{self.base_url}/runs",
                headers=self._headers,
                json={"data": {"protocolId": protocol_id}},
            )
            return resp.json()
        except Exception as e:
            return {"error": str(e)}

    def get_run_status(self, run_id: str) -> Dict:
        """Get status of a running protocol."""
        import requests
        try:
            resp = requests.get(f"{self.base_url}/runs/{run_id}", headers=self._headers)
            return resp.json()
        except Exception as e:
            return {"error": str(e)}

    def pause_run(self, run_id: str) -> Dict:
        """Pause a running protocol."""
        import requests
        try:
            resp = requests.post(
                f"{self.base_url}/runs/{run_id}/pause",
                headers=self._headers,
            )
            return resp.json()
        except Exception as e:
            return {"error": str(e)}

    def resume_run(self, run_id: str) -> Dict:
        """Resume a paused protocol."""
        import requests
        try:
            resp = requests.post(
                f"{self.base_url}/runs/{run_id}/resume",
                headers=self._headers,
            )
            return resp.json()
        except Exception as e:
            return {"error": str(e)}

    def cancel_run(self, run_id: str) -> Dict:
        """Cancel a running protocol."""
        import requests
        try:
            resp = requests.post(
                f"{self.base_url}/runs/{run_id}/cancel",
                headers=self._headers,
            )
            return resp.json()
        except Exception as e:
            return {"error": str(e)}


def generate_assembly_protocol(
    circuit_design: Dict,
    output_path: Optional[str] = None,
) -> str:
    """Convenience function to generate an assembly protocol."""
    gen = OpentronsProtocolGenerator()
    return gen.generate_circuit_assembly_protocol(circuit_design, output_path=output_path)


def generate_transformation_protocol(
    circuit_design: Dict,
    output_path: Optional[str] = None,
) -> str:
    """Convenience function to generate a transformation protocol."""
    gen = OpentronsProtocolGenerator()
    return gen.generate_transformation_protocol(circuit_design, output_path=output_path)
