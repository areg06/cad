"""Low-voltage desk display design; no hardware control or measured results."""

from .validation import number


def lighting_budget(supply_max_v=12.6, resistance_ohm=1500, tolerance=0.05):
    """Conservative per-branch bounds, allowing zero LED forward voltage."""
    voltage = number(supply_max_v, "maximum supply voltage", 0, 12.6)
    resistance = number(resistance_ohm, "LED resistance", 1500, 10000)
    tolerance = number(tolerance, "resistor tolerance", 0, 0.05)
    minimum = resistance * (1 - tolerance)
    current = voltage / minimum
    return {
        "led_count": 8,
        "resistor_min_ohm": minimum,
        "branch_current_upper_a": current,
        "total_current_upper_a": 8 * current,
        "resistor_power_upper_w": voltage**2 / minimum,
        "resistor_rating_w": 0.25,
        "kind": "calculated upper bounds; not measured brightness or temperature",
    }


def desk_electrical_plan():
    """Explicit nets keep the reversible motor output apart from LED power."""
    nets = {
        "INPUT_PLUS": ["J1.+12V", "F1.1"],
        "FUSED_PLUS": ["F1.2", "S1.1"],
        "SWITCHED_PLUS": ["S1.2", "D1.A"],
        "VBUS": ["D1.K", "S2.1", "S3.1"],
        "MOTOR_BUS": ["S2.2", "U1.POWER+", "C1.+", "TVS1.K"],
        "GND": ["J1.0V", "U1.POWER-", "C1.-", "TVS1.A"],
        "MOTOR_A": ["U1.MOTOR_A", "M1.A", "C2.1"],
        "MOTOR_B": ["U1.MOTOR_B", "M1.B", "C2.2"],
        "LIGHTS_PLUS": ["S3.2"],
    }
    leds = []
    for i in range(1, 9):
        nets["LIGHTS_PLUS"].append(f"R{i}.1")
        nets[f"LED_{i}_ANODE"] = [f"R{i}.2", f"LED{i}.A"]
        nets["GND"].append(f"LED{i}.K")
        leds.append(
            {
                "id": f"LED{i}",
                "colour": "blue" if i <= 4 else "yellow",
                "location": "inlet" if i <= 4 else "combustor display",
                "reference": "WP7113QBC/D" if i <= 4 else "WP7113SYD",
                "series_resistor": f"R{i}: 1.5kohm, 5%, 0.25W",
            }
        )
    return {
        "schema_version": 1,
        "purpose": "electric slow-motion desktop turbofan display",
        "supply": "external regulated 12V DC, maximum 12.6V, 2A rated; not purchased",
        "motor": "Pololu3255: 25Dx54mm,4mm D shaft,57RPM typical at12V",
        "driver": (
            "Cytron MD10-POT with supplied potentiometer and run/direction switch"
        ),
        "controls": {
            "S1": "main DC power,SPST,at least3A/24VDC",
            "S2": "motor power,SPST,at least3A/24VDC; start with driver in Stop",
            "S3": "lights power,SPST,at least1A/24VDC",
            "speed": "use U1 supplied potentiometer harness without rewiring it",
            "run_direction": "use U1 supplied switch harness; stop before reversal",
        },
        "protection": {
            "F1": (
                "T1.25A DC-rated fuse,provisional; wiring protection,"
                "not motor stall protection"
            ),
            "D1": "series SS34,3A/40V Schottky: anode S1,cathode VBUS",
            "C1": "470uF/35V electrolytic across MOTOR_BUS/GND,polarity as netlist",
            "TVS1": "SMBJ15A across MOTOR_BUS/GND,cathode to positive; transient only",
            "C2": "100nF/50V nonpolar ceramic across motor terminals",
        },
        "leds": leds,
        "nets": nets,
        "lighting_budget": lighting_budget(),
        "drive": {
            "belt_reduction": 2.0,
            "nominal_lp_rpm": 28.5,
            "reference_upper_lp_rpm": 34.2,
            "upper_basis": "57RPM typical +20%, divided by2; not a guaranteed bound",
            "physical_ceiling_rpm": 60,
            "hp_spool": "unpowered; independently turns by hand",
        },
        "physical_status": (
            "PENDING: actual printer,hardware fit,runout,retention,"
            "temperature,current,RPM,airflow"
        ),
        "airflow": "prescribed inlet/core/bypass diagram; no measured fan delivery",
    }
