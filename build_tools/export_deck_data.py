"""Exports the figures used in the presentation (deck_data.json) from the live warehouse."""
import json
import doc_common as dc

C = dc.conn()
qs, R = dc.results()
DQ = {(s, m): (b, a) for s, m, b, a in C.execute(
    "SELECT source_system, metric, before_value, after_value FROM etl_dq_metrics WHERE batch_id=(SELECT MAX(batch_id) FROM etl_batch_log)")}
ERR = dict(C.execute("SELECT severity, COUNT(*) FROM etl_error_log WHERE batch_id=(SELECT MAX(batch_id) FROM etl_batch_log) GROUP BY 1").fetchall())
d = {
    "ytd": R["Q17"].to_dict("records"),
    "kpi25": R["Q25"].to_dict("records"),
    "dept": R["Q02"].to_dict("records"),
    "slots": R["Q04"].to_dict("records"),
    "rooms": R["Q18"].to_dict("records"),
    "ugpg": R["Q16"].to_dict("records"),
    "r_student": float(R["Q19"].pearson_r[0]), "r_dept": float(R["Q20"].pearson_r[0]),
    "dq": {f"{s}|{m}": v for (s, m), v in DQ.items()},
    "errors": ERR,
    "batches": [dict(zip(["id", "mode", "status", "loaded", "rejected"], r)) for r in
                C.execute("SELECT batch_id, load_mode, status, rows_loaded, rows_rejected FROM etl_batch_log")],
    "facts": {t: C.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in
              ["fact_book_loan", "fact_digital_usage", "fact_room_booking"]},
}
txt = json.dumps(d, indent=1, default=float).replace("NaN", "null")
(dc.ROOT / "build_tools" / "deck_data.json").write_text(txt)
print("deck_data.json written")
