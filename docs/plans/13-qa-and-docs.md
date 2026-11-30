# Task 13: End-to-end QA, performance check, and final documentation

- **Branch:** `chore/qa-and-docs`
- **Depends on:** task 12
- **Spec references:** 3.4, 3.6, 8.1, 8.2, section 11 (all acceptance criteria and extra checks),
  section 12, section 14 (demo scenario), NFR-01–NFR-10

## Goal

Verify the finished application against the specification on the real demo map, fix small defects
found along the way, and finalize the user-facing documentation.

## In scope

- Run the demo scenario from spec section 14 on `maps/stanford-small.osm`.
- Walk through the acceptance checklist below and fix small issues: wording, enabled states, layout
  glitches, unhandled exceptions. Larger defects get their own follow-up issue and MR; list them in the
  MR description instead of fixing them here.
- Measure load time, scene build time, and typical search and experiment times; record them in the MR
  description (8.1: limits are set after prototyping).
- Final `README.md`.
- New `docs/data-sources.md`: data origin, ODbL, attribution, model limitations.
- Add the missing automated tests for edge cases from section 11 if earlier tasks did not cover them.

## Out of scope

New features. Anything listed under section 12 or "Out of scope" in the overview.

## Files

| File                        | Action |
|-----------------------------|--------|
| `README.md`                 | modify (final) |
| `docs/data-sources.md`      | create |
| any source or test file     | modify only for small fixes found during QA |

## Acceptance checklist

Mark each item pass or fail in the MR description.

| Area           | Check                                                                                         | Spec            |
|----------------|-----------------------------------------------------------------------------------------------|-----------------|
| Startup        | `python main.py` starts on a clean venv created per README                                    | AC-01           |
| Loading        | Open `maps/stanford-small.osm`; loading overlay with indeterminate progress; UI stays responsive         | AC-02, AC-03, FR-06 |
| Loading errors | corrupt, non-OSM, empty, and no-roads fixtures show clear errors; the previous map is kept    | AC-18, RS-09    |
| Map            | Gray roads, white nodes with dark border, attribution visible in both tabs                    | AC-04, 3.6      |
| Navigation     | Pan, wheel zoom, `+`, `−`, Fit; Fit returns to the initial extent                             | AC-05, 7.3      |
| Active area    | Zooming in reduces the Experiments node and edge counts; zooming out increases them           | AC-06, AC-14, AC-24 |
| Shared map     | Switching tabs never reloads the file; both tabs show the same file                           | AC-07           |
| Points         | Points are selected only on the active area; a point leaving the view is reset                | AC-08, RS-10    |
| Same point     | End equal to start is rejected with a message                                                 | section 11      |
| Search         | Dijkstra and A* give equal route lengths on the same pair                                     | AC-09           |
| Two-way roads  | A route can use a street that is one-way in OSM in the opposite direction                     | AC-10, 3.4      |
| Visualization  | Red route, green visited nodes, markers on top                                                | AC-11           |
| Footer         | Length, visited nodes, explored edges, time; only the latest run; constant height             | AC-12, AC-21    |
| Algorithm switch | Keeps points and area, clears the result, no auto-run                                       | AC-13           |
| Find Route     | Disabled without two valid points                                                             | AC-20           |
| RS states      | RS-01 to RS-10 as in spec 7.6                                                                 | AC-23           |
| No route       | Points in disconnected parts → "No route found" with actual metrics                          | AC-18, RS-08    |
| Experiments    | Defaults 50/5/42; non-editable combos; run, table, charts, export                             | AC-15–AC-17, AC-22, AC-28 |
| Runs           | No "Algorithm Runs" control; CSV `planned_runs` = 2 × pairs × repeats                         | AC-29           |
| Settings shown once | Settings appear only in Experiment Settings                                              | AC-30           |
| Too few pairs  | A tiny area disables high Point Pairs values; fewer than 10 pairs shows the "zoom out" message | AC-31, FR-35    |
| Reproducibility | Same seed and area give an identical pair list (compare two CSV exports)                     | AC-25, NFR-07   |
| Stale results  | Pan after a run → stale message; the export keeps the original metadata                       | AC-26, EX-06    |
| Settings reset | Changing a setting after a run clears results and disables export                             | AC-32           |
| EX states      | EX-01 to EX-06 as in spec 7.7                                                                 | AC-27           |
| Map replacement | Loading another file resets points, results, and experiment results                          | 3.3             |
| Offline        | Works with networking disabled                                                                | NFR-02, NFR-09  |
| Tests          | `pytest` (including `-m slow`) passes                                                         | AC-19           |

## Implementation notes

### `README.md` (final), in English

1. What RouteLab is (one paragraph) and a screenshot reference to the mockups in `design/`. Note that
   they are visual references and their numbers are placeholders.
2. Requirements and setup, unchanged from earlier tasks and verified on a clean venv.
3. Usage:
   - Route Search: open file, navigate, select points, choose an algorithm, Find Route, Clear.
   - The visible window is the active area.
   - Experiments: settings, Run, table, charts, Export CSV.
   - The CSV format: metadata lines start with `#`; reading with pandas needs `comment="#"`.
4. Tests: `pytest`, `pytest -m "not slow"`.
5. Project structure (short tree).
6. Model limitations: all roads are two-way, the OSMnx `drive` profile excludes service roads, and
   edge weight is geometric length only.
7. Data attribution and license links (point to `docs/data-sources.md`); project license MIT.

### `docs/data-sources.md`

- Source: OpenStreetMap, exported as OSM XML; the demo file `maps/stanford-small.osm` covers the Stanford
  University area (bounds from the file header).
- License: Open Database License (ODbL) 1.0. The attribution "Map data © OpenStreetMap
  contributors" is shown in the UI and written to the CSV metadata. Links:
  <https://www.openstreetmap.org/copyright>, <https://opendatacommons.org/licenses/odbl/1-0/>.
- How to obtain another area (openstreetmap.org → Export, or other OSM extract services); size advice
  based on the measured performance.
- Processing applied: drive filter rules, simplification, UTM projection, edge weight definition, active
  area rule.
- Limitations to state in the research paper: no one-way restrictions (3.4), no turn restrictions, no
  speeds or traffic, border edges of the active area are cut (4.3).

### Performance notes for the MR

Collect on the developer machine:

- `maps/stanford-small.osm`: file size, graph nodes and edges after processing, load time, scene build time;
- one route search per algorithm in full view: visited nodes and time;
- experiment duration with defaults in full view.

## Tests and verification

```bash
pytest
pytest -m slow
python main.py   # run the full demo scenario (spec section 14)
```

## Definition of done

- Every checklist item passes, or has a linked follow-up described in the MR.
- README and `docs/data-sources.md` are complete and accurate.
- All tests pass.

## Commit message

```text
chore: verify acceptance criteria and finalize documentation

- run the demo scenario and acceptance checklist on maps/stanford-small.osm
- fix small issues found during QA
- finalize README usage, limitations and CSV format notes
- document data sources, ODbL attribution and model limitations
```

## MR title

`chore: verify acceptance criteria and finalize documentation`

## MR description

```markdown
## Summary
Final QA pass over RouteLab against docs/spec.md on the demo map, small fixes, and final
user documentation.

## Changes
- README: usage of both tabs, CSV format, model limitations, data attribution
- `docs/data-sources.md`: OpenStreetMap origin, ODbL, processing steps, limitations
- Small fixes found during QA: <list>

## Acceptance checklist
<copy the checklist table with pass/fail for each row>

## Performance (developer machine)
- maps/stanford-small.osm: <size> MB, <nodes> nodes, <edges> edges, load <s> s, scene build <ms> ms
- Full-view search: Dijkstra <visited>/<ms>, A* <visited>/<ms>
- Default experiment (50 pairs × 5 repeats): <s> s

## Follow-ups
<larger issues found, if any>

## How to test
1. `pytest && pytest -m slow`
2. Follow the demo scenario in spec section 14
```
