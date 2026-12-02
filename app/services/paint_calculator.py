STANDARD_DOOR_AREA_SQFT = 21.0    # 3 ft x 7 ft standard interior door
STANDARD_WINDOW_AREA_SQFT = 15.0  # 3 ft x 5 ft standard interior window


def calculate_paint_quantity(
    width_ft: float,
    height_ft: float,
    num_walls: int,
    num_doors: int = 0,
    num_windows: int = 0,
    num_coats: int = 2,
    coverage_sqft_per_litre: float = 110.0,
    door_area_each: float = STANDARD_DOOR_AREA_SQFT,
    window_area_each: float = STANDARD_WINDOW_AREA_SQFT,
) -> dict:
    """
    Calculate wall painting area and estimated paint quantity in litres.

    Formulas:
      Total Wall Area = Width * Height * Number of Walls
      Net Wall Area = Total Wall Area - Door Area - Window Area
      Required Paint = (Net Wall Area * Number of Coats) / Coverage Per Litre
    """
    if width_ft <= 0 or height_ft <= 0:
        raise ValueError("Wall width and height must be greater than zero.")
    if num_walls < 1:
        raise ValueError("Number of walls must be at least 1.")
    if num_doors < 0 or num_windows < 0:
        raise ValueError("Number of doors and windows cannot be negative.")
    if num_coats < 1:
        raise ValueError("Number of coats must be at least 1.")
    if coverage_sqft_per_litre <= 0:
        raise ValueError("Paint coverage per litre must be greater than zero.")

    total_wall_area = round(width_ft * height_ft * num_walls, 2)
    door_area = round(num_doors * door_area_each, 2)
    window_area = round(num_windows * window_area_each, 2)
    raw_net_area = total_wall_area - door_area - window_area

    warning = None
    if raw_net_area < 0:
        net_wall_area = 0.0
        warning = "Door and window deductions exceed total wall area; net paintable area clamped to 0 sq ft."
    else:
        net_wall_area = round(raw_net_area, 2)

    required_litres = round((net_wall_area * num_coats) / coverage_sqft_per_litre, 2)

    return {
        "total_wall_area": total_wall_area,
        "door_area": door_area,
        "window_area": window_area,
        "net_wall_area": net_wall_area,
        "required_litres": required_litres,
        "recommended_purchase_litres": max(1, int(-(-required_litres // 1))) if required_litres > 0 else 0,
        "warning": warning,
        "disclaimer": (
            "Disclaimer: Actual paint consumption varies depending on wall surface porosity, "
            "existing colour contrast, paint brand formulation, primer usage, and brush/roller application method."
        ),
    }
