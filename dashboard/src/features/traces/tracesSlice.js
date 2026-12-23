import { createSelector, createSlice } from '@reduxjs/toolkit';
import sampleReport from '../../data/sample-report.json';

const initialState = {
  report: sampleReport,
  selectedJudgeId: sampleReport.judges[0]?.id ?? null,
  textFilter: '',
  verdictFilter: 'ALL',
};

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
  },
});

export const { judgeSelected, textFilterChanged, verdictFilterChanged, filtersCleared } =
  tracesSlice.actions;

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
