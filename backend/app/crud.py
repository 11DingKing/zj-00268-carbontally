from sqlalchemy.orm import Session
from typing import List, Optional, Dict, Tuple
from . import database as models
from . import schemas
from .carbon_calc import (
    calc_plot_carbon_series,
    PlotCarbonSummary,
    SPECIES_BEF,
    get_species_params,
)
from .carbon_calc import YearlyCarbonResult


def get_farms(db: Session, skip: int = 0, limit: int = 100):
    return db.query(models.ForestFarm).offset(skip).limit(limit).all()


def get_farm(db: Session, farm_id: int):
    return db.query(models.ForestFarm).filter(models.ForestFarm.id == farm_id).first()


def create_farm(db: Session, farm: schemas.ForestFarmCreate):
    db_farm = models.ForestFarm(**farm.model_dump())
    db.add(db_farm)
    db.commit()
    db.refresh(db_farm)
    return db_farm


def get_plots(db: Session, farm_id: Optional[int] = None, tree_species: Optional[str] = None,
              skip: int = 0, limit: int = 200):
    q = db.query(models.Plot)
    if farm_id:
        q = q.filter(models.Plot.farm_id == farm_id)
    if tree_species:
        q = q.filter(models.Plot.tree_species.contains(tree_species))
    return q.offset(skip).limit(limit).all()


def get_plot(db: Session, plot_id: int):
    return db.query(models.Plot).filter(models.Plot.id == plot_id).first()


def get_plot_by_code(db: Session, plot_code: str):
    return db.query(models.Plot).filter(models.Plot.plot_code == plot_code).first()


def create_plot(db: Session, plot: schemas.PlotCreate):
    db_plot = models.Plot(**plot.model_dump())
    db.add(db_plot)
    db.commit()
    db.refresh(db_plot)
    return db_plot


def update_plot(db: Session, plot_id: int, plot_update: schemas.PlotUpdate):
    db_plot = get_plot(db, plot_id)
    if not db_plot:
        return None
    for field, value in plot_update.model_dump(exclude_unset=True).items():
        setattr(db_plot, field, value)
    db.commit()
    db.refresh(db_plot)
    return db_plot


def get_growth_records(db: Session, plot_id: Optional[int] = None):
    q = db.query(models.GrowthRecord)
    if plot_id:
        q = q.filter(models.GrowthRecord.plot_id == plot_id)
    return q.order_by(models.GrowthRecord.record_year).all()


def get_growth_record(db: Session, record_id: int):
    return db.query(models.GrowthRecord).filter(models.GrowthRecord.id == record_id).first()


def create_growth_record(db: Session, gr: schemas.GrowthRecordCreate):
    existing = db.query(models.GrowthRecord).filter(
        models.GrowthRecord.plot_id == gr.plot_id,
        models.GrowthRecord.record_year == gr.record_year
    ).first()
    if existing:
        for field, value in gr.model_dump().items():
            if field != "plot_id" and field != "record_year":
                setattr(existing, field, value)
        db.commit()
        db.refresh(existing)
        return existing
    db_gr = models.GrowthRecord(**gr.model_dump())
    db.add(db_gr)
    db.commit()
    db.refresh(db_gr)
    return db_gr


def update_growth_record(db: Session, record_id: int, gr: schemas.GrowthRecordUpdate):
    db_gr = get_growth_record(db, record_id)
    if not db_gr:
        return None
    for field, value in gr.model_dump(exclude_unset=True).items():
        setattr(db_gr, field, value)
    db.commit()
    db.refresh(db_gr)
    return db_gr


def delete_growth_record(db: Session, record_id: int):
    db_gr = get_growth_record(db, record_id)
    if db_gr:
        db.delete(db_gr)
        db.commit()
        return True
    return False


def get_researchers(db: Session, skip: int = 0, limit: int = 200):
    return db.query(models.Researcher).offset(skip).limit(limit).all()


def get_researcher(db: Session, researcher_id: int):
    return db.query(models.Researcher).filter(models.Researcher.id == researcher_id).first()


def create_researcher(db: Session, r: schemas.ResearcherCreate):
    db_r = models.Researcher(**r.model_dump())
    db.add(db_r)
    db.commit()
    db.refresh(db_r)
    return db_r


def update_researcher(db: Session, researcher_id: int, r: schemas.ResearcherUpdate):
    db_r = get_researcher(db, researcher_id)
    if not db_r:
        return None
    for field, value in r.model_dump(exclude_unset=True).items():
        setattr(db_r, field, value)
    db.commit()
    db.refresh(db_r)
    return db_r


def get_stewardships(db: Session, plot_id: Optional[int] = None, researcher_id: Optional[int] = None):
    q = db.query(models.StewardshipRecord)
    if plot_id:
        q = q.filter(models.StewardshipRecord.plot_id == plot_id)
    if researcher_id:
        q = q.filter(models.StewardshipRecord.researcher_id == researcher_id)
    return q.order_by(models.StewardshipRecord.start_year).all()


def create_stewardship(db: Session, sr: schemas.StewardshipRecordCreate):
    db_sr = models.StewardshipRecord(**sr.model_dump())
    db.add(db_sr)
    db.commit()
    db.refresh(db_sr)
    return db_sr


def update_stewardship(db: Session, sr_id: int, sr: schemas.StewardshipRecordUpdate):
    db_sr = db.query(models.StewardshipRecord).filter(models.StewardshipRecord.id == sr_id).first()
    if not db_sr:
        return None
    for field, value in sr.model_dump(exclude_unset=True).items():
        setattr(db_sr, field, value)
    db.commit()
    db.refresh(db_sr)
    return db_sr


def delete_stewardship(db: Session, sr_id: int):
    db_sr = db.query(models.StewardshipRecord).filter(models.StewardshipRecord.id == sr_id).first()
    if db_sr:
        db.delete(db_sr)
        db.commit()
        return True
    return False


def _plot_growth_tuples(db: Session, plot: models.Plot) -> List[Tuple[int, float]]:
    records = db.query(models.GrowthRecord).filter(
        models.GrowthRecord.plot_id == plot.id
    ).order_by(models.GrowthRecord.record_year).all()
    return [(r.record_year, r.volume_per_ha_m3) for r in records]


def calc_plot_carbon(db: Session, plot_id: int) -> Optional[Dict]:
    plot = get_plot(db, plot_id)
    if not plot:
        return None
    farm = get_farm(db, plot.farm_id)
    growth_tuples = _plot_growth_tuples(db, plot)
    yearly = calc_plot_carbon_series(
        tree_species=plot.tree_species,
        planting_year=plot.planting_year,
        area_hectare=plot.area_hectare,
        growth_records=growth_tuples,
    )

    if not yearly:
        return {
            "plot_id": plot.id,
            "plot_code": plot.plot_code,
            "plot_name": plot.plot_name,
            "tree_species": plot.tree_species,
            "area_hectare": plot.area_hectare,
            "planting_year": plot.planting_year,
            "farm_name": farm.name if farm else "",
            "total_stand_volume_m3": 0.0,
            "total_carbon_stock_t": 0.0,
            "total_carbon_sink_t": 0.0,
            "avg_annual_sink_t": 0.0,
            "yearly_results": [],
        }

    latest = yearly[-1]
    total_sink = sum(y.carbon_sink_t for y in yearly)
    years_span = (yearly[-1].year - yearly[0].year) if len(yearly) > 1 else 1
    avg_sink = total_sink / max(years_span, 1)

    return {
        "plot_id": plot.id,
        "plot_code": plot.plot_code,
        "plot_name": plot.plot_name,
        "tree_species": plot.tree_species,
        "area_hectare": plot.area_hectare,
        "planting_year": plot.planting_year,
        "farm_name": farm.name if farm else "",
        "total_stand_volume_m3": round(latest.volume_m3, 4),
        "total_carbon_stock_t": round(latest.carbon_stock_t, 4),
        "total_carbon_sink_t": round(total_sink, 4),
        "avg_annual_sink_t": round(avg_sink, 4),
        "yearly_results": [y.__dict__ for y in yearly],
    }


def calc_all_plots_carbon(db: Session) -> List[Dict]:
    plots = get_plots(db)
    results = []
    for p in plots:
        r = calc_plot_carbon(db, p.id)
        if r:
            results.append(r)
    return results


def summarize_by_farm(db: Session) -> List[Dict]:
    farms = get_farms(db)
    summaries = []
    for farm in farms:
        farm_plots = get_plots(db, farm_id=farm.id)
        plot_results = [calc_plot_carbon(db, p.id) for p in farm_plots]
        plot_results = [r for r in plot_results if r]

        total_area = sum(p.area_hectare for p in farm_plots)
        total_stock = sum(r["total_carbon_stock_t"] for r in plot_results)
        total_sink = sum(r["total_carbon_sink_t"] for r in plot_results)
        avg_sink = (sum(r["avg_annual_sink_t"] for r in plot_results) / len(plot_results)) if plot_results else 0

        summaries.append({
            "farm_id": farm.id,
            "farm_name": farm.name,
            "plot_count": len(farm_plots),
            "total_area_hectare": round(total_area, 4),
            "total_carbon_stock_t": round(total_stock, 4),
            "total_carbon_sink_t": round(total_sink, 4),
            "avg_annual_sink_t": round(avg_sink, 4),
        })
    return summaries


def summarize_by_species(db: Session) -> List[Dict]:
    plots = get_plots(db)
    species_map: Dict[str, List[models.Plot]] = {}
    for p in plots:
        species_map.setdefault(p.tree_species, []).append(p)

    summaries = []
    for species, species_plots in species_map.items():
        plot_results = [calc_plot_carbon(db, p.id) for p in species_plots]
        plot_results = [r for r in plot_results if r]

        total_area = sum(p.area_hectare for p in species_plots)
        total_stock = sum(r["total_carbon_stock_t"] for r in plot_results)
        total_sink = sum(r["total_carbon_sink_t"] for r in plot_results)
        avg_sink = (sum(r["avg_annual_sink_t"] for r in plot_results) / len(plot_results)) if plot_results else 0

        summaries.append({
            "tree_species": species,
            "plot_count": len(species_plots),
            "total_area_hectare": round(total_area, 4),
            "total_carbon_stock_t": round(total_stock, 4),
            "total_carbon_sink_t": round(total_sink, 4),
            "avg_annual_sink_t": round(avg_sink, 4),
        })
    summaries.sort(key=lambda x: x["total_carbon_stock_t"], reverse=True)
    return summaries


def get_plot_steward_timeline(db: Session, plot_id: int) -> Optional[Dict]:
    plot = get_plot(db, plot_id)
    if not plot:
        return None
    farm = get_farm(db, plot.farm_id)
    stewardships = get_stewardships(db, plot_id=plot_id)
    stewards_details = []
    for sr in stewardships:
        researcher = get_researcher(db, sr.researcher_id)
        if researcher:
            stewards_details.append({
                "stewardship_id": sr.id,
                "researcher_id": researcher.id,
                "name": researcher.name,
                "title": researcher.title,
                "institution": researcher.institution,
                "avatar_color": researcher.avatar_color,
                "start_year": sr.start_year,
                "end_year": sr.end_year,
                "role": sr.role,
                "breeding_work": sr.breeding_work,
                "management_work": sr.management_work,
                "key_achievements": sr.key_achievements,
                "handover_notes": sr.handover_notes,
            })
    return {
        "plot_id": plot.id,
        "plot_code": plot.plot_code,
        "plot_name": plot.plot_name,
        "farm_name": farm.name if farm else "",
        "tree_species": plot.tree_species,
        "planting_year": plot.planting_year,
        "area_hectare": plot.area_hectare,
        "stewards": stewards_details,
    }


def get_species_params_list() -> List[Dict]:
    return [
        {
            "key": k,
            "name": v["name"],
            "bef": v["bef"],
            "carbon_fraction": v["carbon_fraction"],
            "root_to_shoot": v["root_to_shoot"],
        }
        for k, v in SPECIES_BEF.items()
    ]
