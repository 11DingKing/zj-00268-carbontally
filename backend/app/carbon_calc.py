from typing import List, Dict, Optional, Tuple
from pydantic import BaseModel
from dataclasses import dataclass


SPECIES_BEF = {
    "杉木": {"bef": 0.65, "carbon_fraction": 0.5, "root_to_shoot": 0.22, "name": "杉木 (Cunninghamia lanceolata)"},
    "马尾松": {"bef": 0.58, "carbon_fraction": 0.5, "root_to_shoot": 0.24, "name": "马尾松 (Pinus massoniana)"},
    "湿地松": {"bef": 0.55, "carbon_fraction": 0.5, "root_to_shoot": 0.23, "name": "湿地松 (Pinus elliottii)"},
    "火炬松": {"bef": 0.56, "carbon_fraction": 0.5, "root_to_shoot": 0.24, "name": "火炬松 (Pinus taeda)"},
    "黑松": {"bef": 0.52, "carbon_fraction": 0.5, "root_to_shoot": 0.23, "name": "黑松 (Pinus thunbergii)"},
    "水杉": {"bef": 0.50, "carbon_fraction": 0.5, "root_to_shoot": 0.22, "name": "水杉 (Metasequoia glyptostroboides)"},
    "杨树": {"bef": 0.48, "carbon_fraction": 0.5, "root_to_shoot": 0.20, "name": "杨树 (Populus spp.)"},
    "柳树": {"bef": 0.47, "carbon_fraction": 0.5, "root_to_shoot": 0.21, "name": "柳树 (Salix spp.)"},
    "桉树": {"bef": 0.50, "carbon_fraction": 0.5, "root_to_shoot": 0.23, "name": "桉树 (Eucalyptus spp.)"},
    "樟树": {"bef": 0.53, "carbon_fraction": 0.5, "root_to_shoot": 0.24, "name": "樟树 (Cinnamomum camphora)"},
    "檫木": {"bef": 0.54, "carbon_fraction": 0.5, "root_to_shoot": 0.24, "name": "檫木 (Sassafras tzumu)"},
    "栎类": {"bef": 0.58, "carbon_fraction": 0.5, "root_to_shoot": 0.26, "name": "栎类 (Quercus spp.)"},
    "木荷": {"bef": 0.55, "carbon_fraction": 0.5, "root_to_shoot": 0.25, "name": "木荷 (Schima superba)"},
    "枫香": {"bef": 0.54, "carbon_fraction": 0.5, "root_to_shoot": 0.25, "name": "枫香 (Liquidambar formosana)"},
    "相思树": {"bef": 0.52, "carbon_fraction": 0.5, "root_to_shoot": 0.23, "name": "相思树 (Acacia spp.)"},
    "阔叶混交": {"bef": 0.55, "carbon_fraction": 0.5, "root_to_shoot": 0.25, "name": "阔叶混交林"},
    "针阔混交": {"bef": 0.56, "carbon_fraction": 0.5, "root_to_shoot": 0.24, "name": "针阔混交林"},
    "松柏混交": {"bef": 0.55, "carbon_fraction": 0.5, "root_to_shoot": 0.24, "name": "松柏混交林"},
}

DEFAULT_SPECIES_PARAMS = {"bef": 0.55, "carbon_fraction": 0.5, "root_to_shoot": 0.24}


def get_species_params(tree_species: str) -> Dict:
    for key, params in SPECIES_BEF.items():
        if key in tree_species or tree_species in key:
            return params
    return DEFAULT_SPECIES_PARAMS


@dataclass
class YearlyCarbonResult:
    year: int
    volume_m3: float
    biomass_aboveground_t: float
    biomass_total_t: float
    carbon_stock_t: float
    carbon_sink_t: float
    carbon_stock_per_ha_t: float
    carbon_sink_per_ha_t: float
    stand_age: int


def calc_year_carbon(
    tree_species: str,
    volume_per_ha_m3: float,
    area_hectare: float,
    record_year: int,
    planting_year: int,
    prev_carbon_stock: Optional[float] = None,
) -> YearlyCarbonResult:
    params = get_species_params(tree_species)
    bef = params["bef"]
    carbon_fraction = params["carbon_fraction"]
    root_to_shoot = params["root_to_shoot"]

    volume_total = volume_per_ha_m3 * area_hectare
    biomass_ag = volume_total * bef
    biomass_total = biomass_ag * (1 + root_to_shoot)
    carbon_stock = biomass_total * carbon_fraction
    carbon_stock_per_ha = carbon_stock / area_hectare if area_hectare > 0 else 0

    carbon_sink = 0.0
    carbon_sink_per_ha = 0.0
    if prev_carbon_stock is not None:
        carbon_sink = carbon_stock - prev_carbon_stock
        carbon_sink_per_ha = carbon_sink / area_hectare if area_hectare > 0 else 0

    stand_age = record_year - planting_year

    return YearlyCarbonResult(
        year=record_year,
        volume_m3=round(volume_total, 4),
        biomass_aboveground_t=round(biomass_ag, 4),
        biomass_total_t=round(biomass_total, 4),
        carbon_stock_t=round(carbon_stock, 4),
        carbon_sink_t=round(carbon_sink, 4),
        carbon_stock_per_ha_t=round(carbon_stock_per_ha, 4),
        carbon_sink_per_ha_t=round(carbon_sink_per_ha, 4),
        stand_age=stand_age,
    )


def calc_plot_carbon_series(
    tree_species: str,
    planting_year: int,
    area_hectare: float,
    growth_records: List[Tuple[int, float]],
) -> List[YearlyCarbonResult]:
    sorted_records = sorted(growth_records, key=lambda r: r[0])
    results = []
    prev_carbon = None

    for record_year, volume_per_ha in sorted_records:
        r = calc_year_carbon(
            tree_species=tree_species,
            volume_per_ha_m3=volume_per_ha,
            area_hectare=area_hectare,
            record_year=record_year,
            planting_year=planting_year,
            prev_carbon_stock=prev_carbon,
        )
        results.append(r)
        prev_carbon = r.carbon_stock_t

    return results


class PlotCarbonSummary(BaseModel):
    plot_id: int
    plot_code: str
    plot_name: str
    tree_species: str
    area_hectare: float
    planting_year: int
    total_stand_volume_m3: float
    total_carbon_stock_t: float
    total_carbon_sink_t: float
    avg_annual_sink_t: float
    yearly_results: List[Dict]
