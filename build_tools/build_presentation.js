// build_presentation.js - 02_Final_Presentation.pptx (30-minute presentation, structured deck)
// Run: node build_presentation.js   (after export_deck_data.py)
const path = require("path");
const fs = require("fs");
const pptxgen = require("pptxgenjs");

const SKILL_THEME = path.join(__dirname, "apply_theme.js");
const FIG = path.join(__dirname, "figures");
const OUT = path.join(__dirname, "..", "Group09_LibraryDW", "02_Final_Presentation.pptx");
const D = JSON.parse(fs.readFileSync(path.join(__dirname, "deck_data.json"), "utf8"));
const MEMBERS = ["HAKIZIMANA Daniel (26RP00437) - Data Architect & Database Designer",
                 "MUHIZI SHYAKA Patrick (26RP20491) - ETL Specialist & Data Quality Manager",
                 "NIKUZWE Marie Mercie (26RP00265) - Analytics, Reporting & Security Lead"];
const LOGO = path.join(__dirname, "assets", "rp_huye_logo.png");      // 921 x 125
const EMBLEM = path.join(__dirname, "assets", "rp_emblem.png");       // 222 x 108
const NOTES = require("./presentation_notes.js");

const THEME = {
  name: "Library DW", headFontFace: "Times New Roman", bodyFontFace: "Times New Roman",
  colors: { dk1: "1A1A1A", lt1: "FFFFFF", dk2: "14213D", lt2: "EEF3FA",
            accent1: "257DE0", accent2: "F47230", accent3: "00B894", accent4: "F2A600",
            accent5: "6A4CE2", accent6: "DC3C3D", hlink: "257DE0", folHlink: "6A4CE2" },
};
const HEX = { navy: "14213D", ink: "1A1A1A", muted: "5B6578", grid: "E3E7EE", tint: "EEF3FA",
              blue: "257DE0", orange: "F47230", aqua: "00B894", yellow: "F2A600", violet: "6A4CE2", red: "DC3C3D" };

const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE";            // 13.33 x 7.5 in
pres.title = "University Library Analytics - Data Warehouse";
pres.author = "Group 9";
pres.company = "Rwanda Polytechnic - Huye College";
pres.theme = { headFontFace: THEME.headFontFace, bodyFontFace: THEME.bodyFontFace };
const C = pres.SchemeColor;

// ------------------------------------------------------------------ layouts
pres.defineSlideMaster({
  title: "DARK_TITLE", background: { color: C.text2 },
  objects: [
    { rect: { x: 0.8, y: 0.55, w: 5.6, h: 1.0, fill: { color: "FFFFFF" }, rectRadius: 0.1 } },
    { image: { x: 0.95, y: 0.67, w: 5.3, h: 0.72, path: LOGO } },
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.0, w: 11.7, h: 1.5, fontSize: 44, bold: true,
                                color: C.background1, valign: "bottom", align: "left", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.7, w: 11.7, h: 1.0, fontSize: 20,
                                color: "CADCFC", align: "left", valign: "top", margin: 0 }, text: "" } },
  ],
});
pres.defineSlideMaster({
  title: "SECTION", background: { color: C.text2 },
  objects: [
    { rect: { x: 0.8, y: 0.55, w: 3.9, h: 0.75, fill: { color: "FFFFFF" }, rectRadius: 0.1 } },
    { image: { x: 0.92, y: 0.6, w: 3.66, h: 0.5, path: LOGO } },
    { placeholder: { options: { name: "title", type: "title", x: 0.8, y: 2.6, w: 11.7, h: 1.2, fontSize: 40, bold: true,
                                color: C.background1, align: "left", valign: "middle", margin: 0 }, text: "" } },
    { placeholder: { options: { name: "body", type: "body", x: 0.8, y: 3.9, w: 11.7, h: 0.9, fontSize: 18,
                                color: "CADCFC", align: "left", valign: "top", margin: 0 }, text: "" } },
  ],
  slideNumber: { x: 12.3, y: 6.95, w: 0.6, h: 0.35, fontSize: 10, color: "CADCFC" },
});
pres.defineSlideMaster({
  title: "CONTENT", background: { color: C.background1 },
  objects: [
    { image: { x: 11.45, y: 0.33, w: 1.3, h: 0.632, path: EMBLEM } },
    { placeholder: { options: { name: "title", type: "title", x: 0.6, y: 0.35, w: 10.6, h: 0.85, fontSize: 30, bold: true,
                                color: C.text2, align: "left", valign: "middle", margin: 0 }, text: "" } },
    { text: { text: "University Library Analytics DW  ·  Group 9  ·  Rwanda Polytechnic - Huye College", options: { x: 0.6, y: 6.98, w: 8, h: 0.3, fontSize: 10,
                                                                                color: "7A869A", margin: 0 } } },
  ],
  slideNumber: { x: 12.3, y: 6.95, w: 0.6, h: 0.35, fontSize: 10, color: "7A869A" },
});

// ------------------------------------------------------------------ helpers
let section = "";
const ALL = [];
function slide(master, title) {
  const s = pres.addSlide({ masterName: master, sectionTitle: section });
  s.addText(title, { placeholder: "title" });
  ALL.push(s);
  return s;
}
function newSection(t) { pres.addSection({ title: t }); section = t; }
function card(s, x, y, w, h, name, fill) {
  s.addShape(pres.shapes.ROUNDED_RECTANGLE, { x, y, w, h, rectRadius: 0.12, fill: { color: fill || HEX.tint },
                                               line: { color: fill || HEX.tint }, objectName: name });
}
function stat(s, x, y, w, value, label, color, size) {
  s.addText(value, { x, y, w, h: 0.95, fontSize: size || 48, bold: true, color: color || C.text2,
                     margin: 0, isTextBox: true, objectName: "stat " + label });
  s.addText(label, { x, y: y + 0.95, w, h: 0.75, fontSize: 14, color: HEX.muted, margin: 0, valign: "top", isTextBox: true });
}
function bullets(s, items, x, y, w, h, size) {
  s.addText(items.map((t, i) => {
    const runs = Array.isArray(t) ? t : [{ text: t }];
    return runs.map((r, j) => ({ text: r.text, options: { bold: !!r.bold, bullet: j === 0, breakLine: j === runs.length - 1 && i < items.length - 1,
                                                          color: r.color } }));
  }).flat(), { x, y, w, h, fontSize: size || 16, color: C.text1, paraSpaceAfter: 8, valign: "top", margin: 0, isTextBox: true });
}
function img(s, file, x, y, w, h, alt) {
  s.addImage({ path: path.join(FIG, file), x, y, w, h, sizing: { type: "contain", w, h }, altText: alt });
}
function dot(s, x, y, label, color) {
  s.addShape(pres.shapes.OVAL, { x, y, w: 0.55, h: 0.55, fill: { color }, line: { color }, objectName: "icon " + label });
  s.addText(label, { x, y, w: 0.55, h: 0.55, fontSize: 16, bold: true, color: "FFFFFF", align: "center", valign: "middle", margin: 0, isTextBox: true });
}
const CHART_BASE = () => ({
  catAxisLabelColor: HEX.muted, valAxisLabelColor: HEX.muted, catAxisLabelFontFace: "+mn-lt", valAxisLabelFontFace: "+mn-lt",
  catAxisLabelFontSize: 12, valAxisLabelFontSize: 11, valGridLine: { color: HEX.grid, size: 0.75 }, catGridLine: { style: "none" },
  dataLabelFontFace: "+mn-lt", dataLabelFontSize: 11, dataLabelColor: HEX.ink, titleFontFace: "+mn-lt", titleColor: HEX.ink,
  titleFontSize: 14, showLegend: false, valAxisLineShow: false,
});
const fmt = (n) => Math.round(n).toLocaleString("en-US");
const dq = (k) => D.dq[k];

// ================================================================== 1 title
newSection("Introduction");
let s = pres.addSlide({ masterName: "DARK_TITLE", sectionTitle: section });
ALL.push(s);
s.addText("University Library Analytics", { placeholder: "title" });
s.addText("A data warehouse for book lending, digital resources and study rooms", { placeholder: "body" });
s.addText(MEMBERS.join("\n") + "\nGroup 9  ·  Data Mining and Data Warehousing FA1  ·  Rwanda Polytechnic - Huye College  ·  December 2026",
  { x: 0.8, y: 5.3, w: 11.7, h: 1.4, fontSize: 14, color: "CADCFC", margin: 0, valign: "top", isTextBox: true });

// ================================================================== 2 problem
s = slide("CONTENT", "Three systems, one tired Library Director",
  "Today the Director merges three legacy systems by hand every month. Each system speaks its own language: 25 ways to write a department, 3 date formats in one Excel file, 61 ways to write 12 room numbers.");
const probs = [["15+ h", "manual work every month", HEX.red], ["3+ weeks", "before a report is ready", HEX.red],
               ["25", "spellings of 6 department names", HEX.orange], ["61", "spellings of 12 room numbers", HEX.orange]];
probs.forEach((p, i) => { card(s, 0.6 + i * 3.1, 1.5, 2.85, 2.2, "problem " + i); stat(s, 0.85 + i * 3.1, 1.7, 2.45, p[0], p[1], p[2], 40); });
const srcs = [["Book Lending", "MySQL  ·  " + fmt(dq("BOOK_LENDING|rows")[0]) + " rows", HEX.blue],
              ["Digital Resources", "Excel, 4 sheets  ·  " + fmt(dq("DIGITAL|rows")[0]) + " rows", HEX.orange],
              ["Study Room Booking", "Web app CSV  ·  " + fmt(dq("ROOM_BOOKING|rows")[0]) + " rows", HEX.aqua]];
srcs.forEach((p, i) => {
  dot(s, 0.6 + i * 4.15, 4.35, String(i + 1), p[2]);
  s.addText([{ text: p[0], options: { bold: true, breakLine: true, fontSize: 18 } }, { text: p[1], options: { fontSize: 14, color: HEX.muted } }],
    { x: 1.3 + i * 4.15, y: 4.25, w: 3.3, h: 0.9, margin: 0, valign: "top", isTextBox: true });
});
bullets(s, ["Committee cannot answer: who uses the library, when, and is digital replacing print?",
            "No history, no trends, contradictory numbers, manual entry errors"], 0.6, 5.5, 12, 1.2, 16);

// ================================================================== 3 solution
s = slide("CONTENT", "Our answer: a four-tier Kimball data warehouse",
  "Walk the diagram left to right: sources are only read; raw extracts land unchanged in staging; cleansed data goes into the galaxy schema; the presentation tier is views, queries and dashboards. Security and operations cut across all tiers.");
img(s, "architecture.png", 0.6, 1.35, 8.3, 5.4, "Four-tier architecture diagram");
card(s, 9.2, 1.35, 3.5, 5.4, "solution facts");
bullets(s, [[{ text: "Kimball bottom-up", bold: true }, { text: " - one star per process, conformed dimensions" }],
            [{ text: "Galaxy schema", bold: true }, { text: " - 3 facts, 9 dimensions" }],
            [{ text: "ETL in Python", bold: true }, { text: " - 18 numbered rules" }],
            [{ text: "25 SQL queries", bold: true }, { text: " + OLAP views" }],
            [{ text: "3 dashboards", bold: true }, { text: " in Excel" }],
            [{ text: "RBAC, masking, audit, encrypted backups", bold: true }]], 9.45, 1.6, 3.1, 5.0, 15);

// ================================================================== 4 section design
newSection("Design");
s = slide("SECTION", "Design: architecture and dimensional model", "Member 1 presents the architecture and schema decisions.");
s.addText("Kimball vs Inmon  ·  galaxy vs star vs snowflake  ·  grain, keys and the date dimension", { placeholder: "body" });

// ================================================================== 5 schema
s = slide("CONTENT", "Galaxy schema: three stars that share dimensions",
  "Three business processes with different grains -> three fact tables. They share conformed date, department and student dimensions, so we can compare across services. A single fact table would mix grains and fill with NULLs; a snowflake would add joins for no saving on tiny dimensions.");
img(s, "galaxy_schema.png", 0.6, 1.35, 7.6, 5.4, "Galaxy schema diagram");
const why = [["Why galaxy?", "Loans, downloads and bookings have different grains and measures"],
             ["Why not snowflake?", "Dimensions are small; extra joins only slow users down"],
             ["Integrated view", "v_library_usage = the brief's library_usage_fact"],
             ["Key decisions", "Surrogate keys · role-playing date dimension · SCD-2 students · Unknown member 0"]];
why.forEach((w, i) => {
  card(s, 8.5, 1.35 + i * 1.37, 4.2, 1.22, "why " + i);
  s.addText([{ text: w[0], options: { bold: true, breakLine: true, fontSize: 16, color: HEX.navy } }, { text: w[1], options: { fontSize: 14 } }],
    { x: 8.7, y: 1.42 + i * 1.37, w: 3.85, h: 1.1, margin: 0, valign: "middle", isTextBox: true });
});

// ================================================================== 6 grain table
s = slide("CONTENT", "Fact tables at their natural grain",
  "Explain grain and measures. Loans are an accumulating snapshot: the row is updated when the book comes back. Degenerate ids keep lineage to the source.");
const hdr = (t) => ({ text: t, options: { bold: true, color: "FFFFFF", fill: { color: HEX.navy } } });
s.addTable([
  [hdr("Fact table"), hdr("One row ="), hdr("Measures"), hdr("Rows"), hdr("Type")],
  ["fact_book_loan", "one book checkout", "loan_count, loan_duration_days, is_returned, is_overdue", fmt(D.facts.fact_book_loan), "Accumulating snapshot"],
  ["fact_digital_usage", "date x user type x department x resource", "download_count, reading_minutes (+ estimate)", fmt(D.facts.fact_digital_usage), "Transaction"],
  ["fact_room_booking", "one de-duplicated booking", "booking_count, duration_hours, is_walk_in", fmt(D.facts.fact_room_booking), "Transaction"],
], { x: 0.6, y: 1.45, w: 12.1, colW: [2.4, 3.0, 3.8, 1.1, 1.8], fontSize: 14, color: HEX.ink, border: { type: "solid", color: "C9CED8", pt: 0.75 },
     rowH: 0.55, valign: "middle", margin: 0.08 });
const dims = [["dim_date", "1,826 days, Year > Quarter > Month > Day and Week; exam periods", HEX.blue],
              ["dim_student", "pseudonymised (hash + masked id), SCD type 2, key 0 = walk-in", HEX.violet],
              ["dim_department", "6 standard departments + Unknown, School level for drill-up", HEX.aqua],
              ["dim_time_slot", "six 2-hour blocks + 'Morning/Afternoon/Evening' members", HEX.orange]];
dims.forEach((d, i) => {
  const x = 0.6 + (i % 2) * 6.15, y = 4.0 + Math.floor(i / 2) * 1.35;
  dot(s, x, y + 0.2, "D", d[2]);
  s.addText([{ text: d[0], options: { bold: true, breakLine: true, fontSize: 16 } }, { text: d[1], options: { fontSize: 14, color: HEX.muted } }],
    { x: x + 0.75, y: y + 0.05, w: 5.2, h: 1.0, margin: 0, valign: "middle", isTextBox: true });
});

// ================================================================== 7 section ETL
newSection("ETL and data quality");
s = slide("SECTION", "ETL and data quality", "Member 2 presents the pipeline and the cleansing rules.");
s.addText("Staging  ·  18 numbered rules  ·  full and incremental loads  ·  rollback on failure", { placeholder: "body" });

// ================================================================== 8 pipeline
s = slide("CONTENT", "The pipeline: extract, stage, cleanse, load, validate",
  "Every row that is rejected or corrected is logged with its rule id. If post-load validation fails, the whole batch rolls back: the warehouse is never half loaded. Incremental mode: new ids inserted, returned books updated, digital rows after the watermark.");
const steps = [["1", "Extract", "read all sources as text", HEX.blue], ["2", "Stage", "raw rows in stg_*, kept for audit", HEX.yellow],
               ["3", "Cleanse", "dedupe, standardise, dates to ISO, validate", HEX.aqua], ["4", "Load", "dimensions (SCD-2) then facts", HEX.orange],
               ["5", "Validate", "FK, uniqueness, keys - else ROLLBACK", HEX.violet]];
steps.forEach((p, i) => {
  const x = 0.6 + i * 2.48;
  card(s, x, 1.5, 2.25, 2.3, "step " + p[1]);
  dot(s, x + 0.2, 1.7, p[0], p[3]);
  s.addText([{ text: p[1], options: { bold: true, breakLine: true, fontSize: 18 } }, { text: p[2], options: { fontSize: 14, color: HEX.muted } }],
    { x: x + 0.2, y: 2.4, w: 1.9, h: 1.3, margin: 0, valign: "top", isTextBox: true });
});
const b1 = D.batches[0], b2 = D.batches[D.batches.length - 1];
card(s, 0.6, 4.15, 5.9, 2.55, "batches");
s.addText([{ text: "Demonstrated runs", options: { bold: true, breakLine: true, fontSize: 18, color: HEX.navy } },
           { text: `Batch ${b1.id}  FULL as of 31 Oct 2026: ${fmt(b1.loaded)} rows loaded`, options: { bullet: true, breakLine: true } },
           { text: `Batch ${b2.id}  INCREMENTAL: ${fmt(b2.loaded)} new rows + 144 returned loans updated`, options: { bullet: true, breakLine: true } },
           { text: "Same result as a fresh full load; ~7 seconds per run", options: { bullet: true } }],
  { x: 0.85, y: 4.3, w: 5.5, h: 2.3, fontSize: 15, margin: 0, valign: "top", paraSpaceAfter: 6, isTextBox: true });
card(s, 6.8, 4.15, 5.9, 2.55, "errors");
s.addText([{ text: "Failure handling", options: { bold: true, breakLine: true, fontSize: 18, color: HEX.navy } },
           { text: `ERROR = row rejected (${D.errors.ERROR} in last batch)`, options: { bullet: true, breakLine: true } },
           { text: `WARNING = row fixed / duplicate removed (${fmt(D.errors.WARNING)})`, options: { bullet: true, breakLine: true } },
           { text: "Batch failure = full rollback, status FAILED, warehouse unchanged", options: { bullet: true } }],
  { x: 7.05, y: 4.3, w: 5.5, h: 2.3, fontSize: 15, margin: 0, valign: "top", paraSpaceAfter: 6, isTextBox: true });

// ================================================================== 9 DQ before/after (native chart)
s = slide("CONTENT", "Data quality: every coded value now has one spelling",
  "Before vs after, from the ETL's own profiling table. Distinct spellings collapse to the controlled vocabulary; duplicates go to zero. Remaining NULL return dates are genuine 'Not Returned' loans and are flagged, not errors.");
const dqItems = [["Department / faculty spellings", dq("BOOK_LENDING|distinct department spellings")[0], 6],
                 ["Room number spellings", dq("ROOM_BOOKING|distinct room number spellings")[0], 12],
                 ["Time slot spellings", dq("ROOM_BOOKING|distinct time slot spellings")[0], 9],
                 ["Resource type spellings", dq("DIGITAL|distinct resource type spellings")[0], 3],
                 ["Purpose spellings", dq("ROOM_BOOKING|distinct purpose spellings")[0], 5]];
s.addChart(pres.charts.BAR, [
  { name: "Before ETL", labels: dqItems.map((d) => d[0]), values: dqItems.map((d) => d[1]) },
  { name: "After ETL", labels: dqItems.map((d) => d[0]), values: dqItems.map((d) => d[2]) }],
  Object.assign(CHART_BASE(), { x: 0.6, y: 1.4, w: 7.2, h: 5.3, barDir: "bar", barGapWidthPct: 60, chartColors: ["9AA4B5", HEX.aqua],
    showValue: true, dataLabelPosition: "outEnd", showLegend: true, legendPos: "t", legendFontFace: "+mn-lt", legendFontSize: 12,
    catAxisOrientation: "maxMin", showTitle: true, title: "Distinct spellings per field" }));
const dupBefore = dq("BOOK_LENDING|exact duplicate rows (same TransactionID)")[0] + dq("DIGITAL|exact duplicate rows")[0] +
                  dq("ROOM_BOOKING|exact duplicate rows (same BookingID)")[0];
const nonIso = dq("BOOK_LENDING|date values not in ISO 8601")[0] + dq("ROOM_BOOKING|dates not in ISO 8601")[0];
card(s, 8.2, 1.4, 4.5, 5.3, "dq stats");
stat(s, 8.5, 1.6, 4.0, fmt(dupBefore) + " -> 0", "exact duplicate rows (plus logical and near duplicates)", HEX.navy);
stat(s, 8.5, 3.3, 4.0, fmt(nonIso) + " -> 0", "dates not in ISO 8601 (+ 3 formats in Excel)", HEX.navy);
stat(s, 8.5, 5.0, 4.0, "0", "foreign-key violations after load", HEX.aqua);

// ================================================================== 10 section analytics
newSection("Analytics and insights");
s = slide("SECTION", "OLAP and what the data tells us", "Member 3 presents the queries, OLAP operations and insights.");
s.addText("25 queries  ·  drill-down, roll-up, slice, dice, pivot  ·  correlation, forecast, anomalies", { placeholder: "body" });

// ================================================================== 11 OLAP
s = slide("CONTENT", "All five OLAP operations, on one cube",
  "v_usage_cube is the ROLAP cube: time hierarchy, department, user level, service. Show the drill-down path on the chart: year, then 2025 by quarter, then Q2 by month, then May by day.");
img(s, "c08_drilldown.png", 0.6, 1.35, 12.1, 3.2, "Drill-down from year to day for room bookings");
const ops = [["Drill-down", "Q08-Q11  Year > Quarter > Month > Day"], ["Roll-up", "Q12  Day > Week > Month"],
             ["Slice", "Q13  2024-Q1 only"], ["Dice", "Q14  Engineering x March x students"], ["Pivot", "Q15  departments x resource types"]];
ops.forEach((o, i) => {
  const x = 0.6 + i * 2.48;
  card(s, x, 4.85, 2.25, 1.85, "op " + o[0]);
  s.addText([{ text: o[0], options: { bold: true, breakLine: true, fontSize: 18, color: HEX.navy } }, { text: o[1], options: { fontSize: 14, color: HEX.muted } }],
    { x: x + 0.18, y: 4.95, w: 1.95, h: 1.65, margin: 0, valign: "top", isTextBox: true });
});

// ================================================================== 12 digital vs print
const y = D.ytd;
s = slide("CONTENT", "Digital is replacing print",
  "Same months each year (January to November). Downloads per loan went from 9 to 22. Loans fall ~14% a year; downloads grow 30-40% a year. Recommendation: shift part of the print budget to e-resources, especially journals for graduate programmes.");
s.addChart(pres.charts.BAR, [{ name: "Downloads per physical loan", labels: y.map((r) => String(r.year_num)), values: y.map((r) => r.downloads_per_loan) }],
  Object.assign(CHART_BASE(), { x: 0.6, y: 1.4, w: 6.6, h: 5.3, barDir: "col", barGapWidthPct: 70, chartColors: [HEX.orange],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", showTitle: true,
    title: "Digital downloads per physical loan (Jan-Nov)", valAxisHidden: true, valGridLine: { style: "none" } }));
const last = y[y.length - 1];
card(s, 7.6, 1.4, 5.1, 2.5, "dl growth");
stat(s, 7.9, 1.6, 4.6, (last.downloads_yoy_pct > 0 ? "+" : "") + last.downloads_yoy_pct.toFixed(0) + "%", "digital downloads, Jan-Nov 2026 vs 2025", HEX.orange);
card(s, 7.6, 4.2, 5.1, 2.5, "loan fall");
stat(s, 7.9, 4.4, 4.6, last.loans_yoy_pct.toFixed(0) + "%", "physical loans, same period", HEX.blue);

// ================================================================== 13 peak times
s = slide("CONTENT", "Rooms peak Tuesday-Thursday, 14:00-16:00",
  "Heat map: darker = more bookings. The 14:00-16:00 slot alone takes a quarter of all exact-time bookings. Use it for staff rotas and opening hours.");
img(s, "c03_peak_heatmap.png", 0.6, 1.35, 6.2, 5.4, "Heat map of room bookings by weekday and part of day");
const sl = D.slots;
s.addChart(pres.charts.BAR, [{ name: "Bookings", labels: sl.map((r) => r.slot_label), values: sl.map((r) => r.bookings) }],
  Object.assign(CHART_BASE(), { x: 7.1, y: 1.4, w: 5.6, h: 5.3, barDir: "col", barGapWidthPct: 50, chartColors: [HEX.aqua],
    showValue: true, dataLabelPosition: "outEnd", showTitle: true, title: "Bookings per 2-hour slot", catAxisLabelFontSize: 11,
    valAxisHidden: true, valGridLine: { style: "none" } }));

// ================================================================== 14 rooms
const rm = D.rooms;
s = slide("CONTENT", "Equipment, not size, makes a room popular",
  "Top five rooms all have a projector. The 20-seat seminar room is used less than the 8-seat media room. Single pods and the silent carrel are the least used: candidates for conversion into group rooms.");
s.addChart(pres.charts.BAR, [{ name: "Utilisation %", labels: rm.map((r) => r.room_number + " " + r.room_type), values: rm.map((r) => r.utilisation_pct) }],
  Object.assign(CHART_BASE(), { x: 0.6, y: 1.4, w: 7.6, h: 5.3, barDir: "bar", barGapWidthPct: 45, chartColors: [HEX.aqua],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0.0", catAxisOrientation: "maxMin", catAxisLabelFontSize: 11,
    showTitle: true, title: "Room utilisation, % of opening hours", valAxisHidden: true, valGridLine: { style: "none" } }));
card(s, 8.6, 1.4, 4.1, 5.3, "room insight");
s.addText([{ text: "Why?", options: { bold: true, breakLine: true, fontSize: 20, color: HEX.navy } },
           { text: "Top 5 rooms all have a projector", options: { bullet: true, breakLine: true } },
           { text: "R202 Media Room: 4 PCs, " + rm[0].utilisation_pct + "% used", options: { bullet: true, breakLine: true } },
           { text: "20-seat R301 under-used (" + rm.find((r) => r.room_number === "R301").utilisation_pct + "%)", options: { bullet: true, breakLine: true } },
           { text: "Pods & carrel least used: convert to group rooms", options: { bullet: true } }],
  { x: 8.85, y: 1.6, w: 3.7, h: 4.9, fontSize: 16, margin: 0, valign: "top", paraSpaceAfter: 10, isTextBox: true });

// ================================================================== 15 departments + UG/PG
const dp = D.dept.slice().sort((a, b) => b.activity_per_student - a.activity_per_student);
const ug = D.ugpg.find((r) => r.student_level === "Undergraduate"), pg = D.ugpg.find((r) => r.student_level === "Graduate");
s = slide("CONTENT", "Engineering leads in volume, Health Sciences per head",
  "Totals favour big departments; per registered student, Health Sciences is the most active. Graduate students borrow and book far more per head, and half of their downloads are journals.");
s.addChart(pres.charts.BAR, [{ name: "Activity per student", labels: dp.map((r) => r.department_name), values: dp.map((r) => r.activity_per_student) }],
  Object.assign(CHART_BASE(), { x: 0.6, y: 1.4, w: 6.8, h: 5.3, barDir: "bar", barGapWidthPct: 45, chartColors: [HEX.blue],
    showValue: true, dataLabelPosition: "outEnd", dataLabelFormatCode: "0", catAxisOrientation: "maxMin",
    showTitle: true, title: "Library activities per registered student", valAxisHidden: true, valGridLine: { style: "none" } }));
card(s, 7.8, 1.4, 4.9, 2.5, "pg loans");
stat(s, 8.1, 1.6, 4.4, (pg.loans_per_student / ug.loans_per_student).toFixed(1) + "x", "books borrowed per graduate vs undergraduate student", HEX.violet);
card(s, 7.8, 4.2, 4.9, 2.5, "pg journals");
stat(s, 8.1, 4.4, 4.4, pg.journal_share_pct.toFixed(0) + "%", "of graduate downloads are journals (undergraduates " + ug.journal_share_pct.toFixed(0) + "%)", HEX.violet);

// ================================================================== 16 advanced analytics
s = slide("CONTENT", "Advanced analytics found an outage nobody reported",
  "Correlation r = 0.87 at student level: heavy borrowers also book rooms. Forecast: trend x seasonal index, back-tested at 11-12% error for loans and rooms. Anomaly detection compares each week with the same week of other years, so exams and holidays are not flagged; only the two outage weeks in July 2025 are.");
img(s, "c18_anomaly.png", 0.6, 1.35, 7.9, 3.0, "Weekly digital sessions with the July 2025 outage flagged");
img(s, "c17_forecast.png", 0.6, 4.45, 7.9, 2.3, "Six-month forecast per service");
card(s, 8.8, 1.35, 3.9, 1.75, "corr");
stat(s, 9.05, 1.45, 3.5, "r = " + D.r_student.toFixed(2), "loans vs room bookings per student", HEX.navy);
card(s, 8.8, 3.25, 3.9, 1.75, "outage");
stat(s, 9.05, 3.35, 3.5, "-93%", "e-resource use, 2025 weeks 29-30 (outage)", HEX.red);
card(s, 8.8, 5.15, 3.9, 1.6, "forecast");
s.addText([{ text: "Forecast to May 2027", options: { bold: true, breakLine: true, fontSize: 16, color: HEX.navy } },
           { text: "digital keeps growing; loans keep falling", options: { fontSize: 14, color: HEX.muted } }],
  { x: 9.05, y: 5.25, w: 3.5, h: 1.4, margin: 0, valign: "middle", isTextBox: true });

// ================================================================== 17 dashboards
newSection("Dashboards and demo");
s = slide("CONTENT", "Three dashboards, one per audience",
  "Live demo: open the Executive dashboard and switch the year; open the Department dashboard and switch Engineering to Education; open the Operational dashboard and pick July 2025 to show the outage month.");
[["executive_dashboard.jpg", "Executive  ·  Library Director"], ["department_dashboard.jpg", "Department  ·  heads of department"],
 ["operational_dashboard.jpg", "Operational  ·  library staff"]].forEach((d, i) => {
  const x = 0.6 + i * 4.1;
  card(s, x, 1.4, 3.9, 4.0, "dash " + i, "F4F6FA");
  img(s, d[0], x + 0.1, 1.5, 3.7, 3.8, d[1]);
  s.addText(d[1], { x, y: 5.5, w: 3.9, h: 0.4, fontSize: 15, bold: true, color: HEX.navy, margin: 0, isTextBox: true });
});
bullets(s, ["Yellow drop-down cells drive formulas and charts - no macros, opens in Excel, LibreOffice and Google Sheets",
            "Refreshed after every nightly ETL in about 20 seconds"], 0.6, 6.0, 12.1, 0.9, 15);

// ================================================================== 17b Metabase
s = slide("CONTENT", "Web dashboards in Metabase");
img(s, "metabase_executive.png", 0.6, 1.35, 6.0, 4.7, "Metabase executive dashboard");
img(s, "metabase_operational.png", 6.75, 1.35, 6.0, 4.7, "Metabase operational dashboard");
bullets(s, ["Metabase (open-source, web-based) on the same warehouse: Executive, Department, Operational and OLAP dashboards",
            "Built automatically through Metabase's API (setup_metabase.py): 37 SQL questions, drop-down filters, Group 9 colours"],
        0.6, 6.15, 12.1, 0.8, 14);

// ================================================================== 18 security
newSection("Security and operations");
s = slide("CONTENT", "Least privilege, private by design",
  "Three roles. Department heads only see their own department through filtered views. Real StudentIDs live in one admin-only table; everyone else sees a salted hash and STU-****-118. Everyone signs in with their own password. Every access is audited. 21 automated tests prove it, including a sub-query trick and account lockout.");
const roles = [["admin", "everything; may reveal a student id - always audited", HEX.navy],
               ["analyst", "read-only on dimensions, facts and views; masked ids only", HEX.blue],
               ["dept_head", "own department only, through my_* views", HEX.aqua]];
roles.forEach((r, i) => {
  card(s, 0.6, 1.4 + i * 1.3, 6.6, 1.15, "role " + r[0]);
  dot(s, 0.85, 1.7 + i * 1.3, String(i + 1), r[2]);
  s.addText([{ text: r[0], options: { bold: true, breakLine: true, fontSize: 18 } }, { text: r[1], options: { fontSize: 14, color: HEX.muted } }],
    { x: 1.6, y: 1.45 + i * 1.3, w: 5.4, h: 1.05, margin: 0, valign: "middle", isTextBox: true });
});
bullets(s, ["Own username + password per user (PBKDF2 hash, lockout after 5 tries), also on Metabase",
            "Pseudonymised StudentID (salted SHA-256) + masked display id",
            "TLS in transit; InnoDB and backups encrypted at rest",
            "sec_audit_log: logins, queries, denials, reveals, ETL, backups"], 0.6, 5.35, 6.6, 1.55, 13);
card(s, 7.6, 1.4, 5.1, 5.3, "tests");
stat(s, 7.9, 1.7, 4.6, "21 / 21", "security test scenarios pass (security_demo.py)", HEX.aqua);
s.addText([{ text: "Blocked in the tests:", options: { bold: true, breakLine: true } },
           { text: "analyst reading real StudentIDs, even via a sub-query", options: { bullet: true, breakLine: true } },
           { text: "analyst deleting fact rows", options: { bullet: true, breakLine: true } },
           { text: "CS head reading all departments", options: { bullet: true, breakLine: true } },
           { text: "unknown user or wrong password", options: { bullet: true, breakLine: true } },
           { text: "5 wrong passwords: account locked", options: { bullet: true } }],
  { x: 7.9, y: 3.7, w: 4.6, h: 2.8, fontSize: 15, margin: 0, valign: "top", paraSpaceAfter: 6, isTextBox: true });

// ================================================================== 19 backup
s = slide("CONTENT", "Tested backup and recovery",
  "Weekly full + daily incremental, compressed and AES-encrypted, SHA-256 checksums. The automated restore test restores a full backup and a point-in-time chain and compares every table with the live warehouse: identical. A tampered file is rejected.");
const plan = [["Sun", "Full backup", HEX.navy], ["Mon-Sat", "Incremental after ETL", HEX.blue], ["Wed", "Optional differential", HEX.violet],
              ["Weekly", "Automated restore test", HEX.aqua]];
plan.forEach((p, i) => {
  const x = 0.6 + i * 3.08;
  card(s, x, 1.45, 2.85, 1.65, "plan " + i);
  s.addText([{ text: p[0], options: { bold: true, breakLine: true, fontSize: 20, color: p[2] } }, { text: p[1], options: { fontSize: 15 } }],
    { x: x + 0.2, y: 1.55, w: 2.5, h: 1.45, margin: 0, valign: "middle", isTextBox: true });
});
[["24 h", "RPO - max. data loss (sources can be re-extracted)", HEX.navy], ["< 1 h", "RTO target; measured restore < 1 s", HEX.navy],
 ["3 / 3", "restore tests pass: full, point-in-time, tamper", HEX.aqua]].forEach((p, i) => {
  card(s, 0.6 + i * 4.1, 3.5, 3.85, 2.2, "rto " + i);
  stat(s, 0.85 + i * 4.1, 3.7, 3.4, p[0], p[1], p[2]);
});
bullets(s, ["3-2-1 rule: 3 copies, 2 media, 1 off-site; keys kept apart from backups"], 0.6, 6.05, 12.1, 0.6, 15);

// ================================================================== 20 results
newSection("Conclusion");
s = slide("CONTENT", "From 3 weeks to under a minute",
  "Close with the before/after and the recommendations to the Library Committee.");
const ba = [["Before", ["15+ hours of manual merging each month", "3+ weeks to a report", "Contradictory numbers", "No history or trends"], "F7E3E3", HEX.red],
            ["Now", ["ETL in ~7 seconds, nightly", "Dashboards refresh automatically", "One cleaned, audited version of the truth", "35 months of history, forecasts, alerts"], "E0F6F0", "00806A"]];
ba.forEach((b, i) => {
  const x = 0.6 + i * 6.15;
  card(s, x, 1.45, 5.95, 2.9, "ba " + b[0], b[2]);
  s.addText([{ text: b[0], options: { bold: true, breakLine: true, fontSize: 22, color: b[3] } }].concat(
    b[1].map((t, j) => ({ text: t, options: { bullet: true, breakLine: j < b[1].length - 1, fontSize: 16 } }))),
    { x: x + 0.3, y: 1.6, w: 5.4, h: 2.65, margin: 0, valign: "top", paraSpaceAfter: 6, isTextBox: true });
});
s.addText("Recommendations", { x: 0.6, y: 4.6, w: 12, h: 0.45, fontSize: 20, bold: true, color: HEX.navy, margin: 0, isTextBox: true });
bullets(s, ["Move part of the print budget to e-resources, starting with journals for graduate programmes",
            "Add staff and opening hours on Tuesday-Thursday afternoons and in exam months",
            "Convert under-used pods into projector-equipped group rooms",
            "Ask the e-resource vendor for outage alerts and StudentID-level usage"], 0.6, 5.1, 12.1, 1.75, 15);

// ================================================================== 21 thanks
s = pres.addSlide({ masterName: "DARK_TITLE", sectionTitle: section });
ALL.push(s);
s.addText("Thank you - questions?", { placeholder: "title" });
s.addText("Live demo: ETL run  ·  queries  ·  dashboards  ·  security tests  ·  restore test", { placeholder: "body" });
s.addText("All files: GitHub repository Group9  ·  Group09_LibraryDW.zip", { x: 0.8, y: 5.4, w: 11.7, h: 0.5, fontSize: 14, color: "CADCFC", margin: 0, isTextBox: true });

if (ALL.length !== NOTES.length) throw new Error(`notes: ${NOTES.length} for ${ALL.length} slides`);
ALL.forEach((sl, i) => sl.addNotes(NOTES[i]));

(async () => {
  await pres.writeFile({ fileName: OUT });
  const { applyTheme } = require(SKILL_THEME);
  await applyTheme(OUT, THEME);
  console.log("written", OUT);
})();
