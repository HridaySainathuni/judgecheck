import { createSelector, createSlice } from '@reduxjs/toolkit';
import sampleReport from '../../data/sample-report.json';

// The JSON report format the Python CLI exports with --json. The
// sample fixture carries the same schema and version, plus
// sample: true and a sample label.
export const REPORT_SCHEMA = 'judgecheck.report';
export const REPORT_SCHEMA_VERSION = 1;

const initialState = {
  report: sampleReport,
  selectedJudgeId: sampleReport.judges[0]?.id ?? null,
  textFilter: '',
  verdictFilter: 'ALL',
  loadError: null,
};

// Return an error message when `report` is not a judgecheck JSON
// report this dashboard can show, or null when it is. Checks the
// schema and version first, then the judge, summary, and result
// fields the page reads, so a wrong or truncated file fails with a
// named reason instead of a blank page.
export function validateReport(report) {
  if (!report || typeof report !== 'object' || Array.isArray(report)) {
    return 'That file is not a judgecheck report: expected a JSON object.';
  }
  if (report.schema !== REPORT_SCHEMA) {
    return `That file is not a judgecheck report: schema must be "${REPORT_SCHEMA}".`;
  }
  if (report.schema_version !== REPORT_SCHEMA_VERSION) {
    return (
      `Unsupported report schema_version ${JSON.stringify(report.schema_version)}: ` +
      `this dashboard reads version ${REPORT_SCHEMA_VERSION}.`
    );
  }
  if (!Array.isArray(report.judges) || report.judges.length === 0) {
    return 'That report has no judges: expected a non-empty "judges" list.';
  }
  for (const judge of report.judges) {
    if (!judge || typeof judge.id !== 'string' || typeof judge.label !== 'string') {
      return 'That report has a judge without a string "id" and "label".';
    }
    const summary = judge.summary;
    if (
      !summary ||
      typeof summary.total !== 'number' ||
      typeof summary.passes !== 'number' ||
      !(summary.pass_rate === null || typeof summary.pass_rate === 'number') ||
      !Array.isArray(summary.wilson_95) ||
      summary.wilson_95.length !== 2 ||
      summary.wilson_95.some((bound) => typeof bound !== 'number')
    ) {
      return `That report has an invalid summary for judge "${judge.id}".`;
    }
    if (!Array.isArray(judge.results)) {
      return `That report has no results list for judge "${judge.id}".`;
    }
    for (const result of judge.results) {
      if (
        !result ||
        typeof result.trace_id !== 'string' ||
        !['PASS', 'FAIL'].includes(result.verdict) ||
        typeof result.rationale !== 'string'
      ) {
        return `That report has an invalid result for judge "${judge.id}".`;
      }
    }
  }
  return null;
}

// Fill in the display fields an older or hand-written report might
// omit, so the table never renders undefined.
function normalizeReport(report) {
  return {
    ...report,
    sample: report.sample === true,
    judges: report.judges.map((judge) => ({
      ...judge,
      results: judge.results.map((result) => ({
        input: '',
        output: '',
        model: null,
        ...result,
      })),
    })),
  };
}

const tracesSlice = createSlice({
  name: 'traces',
  initialState,
  reducers: {
    judgeSelected(state, action) {
      if (state.report.judges.some((judge) => judge.id === action.payload)) {
        state.selectedJudgeId = action.payload;
      }
    },
    textFilterChanged(state, action) {
      state.textFilter = action.payload;
    },
    verdictFilterChanged(state, action) {
      if (['ALL', 'PASS', 'FAIL'].includes(action.payload)) {
        state.verdictFilter = action.payload;
      }
    },
    filtersCleared(state) {
      state.textFilter = '';
      state.verdictFilter = 'ALL';
    },
    reportLoaded(state, action) {
      const error = validateReport(action.payload);
      if (error) {
        // Keep the current report on screen; only name the problem.
        state.loadError = error;
        return;
      }
      state.report = normalizeReport(action.payload);
      state.selectedJudgeId = state.report.judges[0]?.id ?? null;
      state.textFilter = '';
      state.verdictFilter = 'ALL';
      state.loadError = null;
    },
    reportLoadFailed(state, action) {
      state.loadError = action.payload;
    },
    reportResetToSample(state) {
      state.report = sampleReport;
      state.selectedJudgeId = sampleReport.judges[0]?.id ?? null;
      state.textFilter = '';
      state.verdictFilter = 'ALL';
      state.loadError = null;
    },
  },
});

export const {
  judgeSelected,
  textFilterChanged,
  verdictFilterChanged,
  filtersCleared,
  reportLoaded,
  reportLoadFailed,
  reportResetToSample,
} = tracesSlice.actions;

export default tracesSlice.reducer;

const selectTracesState = (state) => state.traces;

export const selectReport = createSelector([selectTracesState], (traces) => traces.report);
export const selectJudges = createSelector([selectReport], (report) => report.judges);
export const selectSelectedJudgeId = createSelector(
  [selectTracesState],
  (traces) => traces.selectedJudgeId,
);
export const selectTextFilter = createSelector(
  [selectTracesState],
  (traces) => traces.textFilter,
);
export const selectVerdictFilter = createSelector(
  [selectTracesState],
  (traces) => traces.verdictFilter,
);
export const selectLoadError = createSelector(
  [selectTracesState],
  (traces) => traces.loadError,
);

export const selectSelectedJudge = createSelector(
  [selectJudges, selectSelectedJudgeId],
  (judges, selectedJudgeId) =>
    judges.find((judge) => judge.id === selectedJudgeId) ?? judges[0] ?? null,
);

export const selectFilteredResults = createSelector(
  [selectSelectedJudge, selectTextFilter, selectVerdictFilter],
  (judge, textFilter, verdictFilter) => {
    if (!judge) return [];
    const needle = textFilter.trim().toLowerCase();
    return judge.results.filter((result) => {
      if (verdictFilter !== 'ALL' && result.verdict !== verdictFilter) return false;
      if (!needle) return true;
      const haystack = [result.trace_id, result.input, result.output, result.rationale]
        .join(' ')
        .toLowerCase();
      return haystack.includes(needle);
    });
  },
);

// Summary of what is currently shown after filtering, alongside the
// judge's full-report summary from the fixture.
export const selectResultsSummary = createSelector(
  [selectSelectedJudge, selectFilteredResults],
  (judge, filtered) => {
    const passes = filtered.filter((result) => result.verdict === 'PASS').length;
    return {
      shown: filtered.length,
      shownPasses: passes,
      shownFails: filtered.length - passes,
      total: judge?.summary.total ?? 0,
      passes: judge?.summary.passes ?? 0,
      passRate: judge?.summary.pass_rate ?? null,
      wilson95: judge?.summary.wilson_95 ?? null,
    };
  },
);
