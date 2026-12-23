import { describe, expect, it } from 'vitest';
import reducer, {
  filtersCleared,
  judgeSelected,
  selectFilteredResults,
  selectResultsSummary,
  selectSelectedJudge,
  textFilterChanged,
  verdictFilterChanged,
} from './tracesSlice.js';

function stateWith(actions) {
  return { traces: actions.reduce(reducer, reducer(undefined, { type: '@@init' })) };
}

describe('traces reducer', () => {
  it('starts on the first judge with no filters and sample data labelled', () => {
    const state = stateWith([]);
    expect(state.traces.selectedJudgeId).toBe('relevance');
    expect(state.traces.textFilter).toBe('');
    expect(state.traces.verdictFilter).toBe('ALL');
    expect(state.traces.report.sample).toBe(true);
  });

  it('selects a known judge and ignores an unknown one', () => {
    expect(stateWith([judgeSelected('grounding')]).traces.selectedJudgeId).toBe('grounding');
    expect(stateWith([judgeSelected('nope')]).traces.selectedJudgeId).toBe('relevance');
  });

  it('accepts only ALL, PASS, or FAIL verdict filters', () => {
    expect(stateWith([verdictFilterChanged('FAIL')]).traces.verdictFilter).toBe('FAIL');
    expect(stateWith([verdictFilterChanged('MAYBE')]).traces.verdictFilter).toBe('ALL');
  });

  it('clears text and verdict filters', () => {
    const state = stateWith([
      textFilterChanged('paris'),
      verdictFilterChanged('PASS'),
      filtersCleared(),
    ]);
    expect(state.traces.textFilter).toBe('');
    expect(state.traces.verdictFilter).toBe('ALL');
  });
});

describe('trace selectors', () => {
  it('filters by verdict for the selected judge', () => {
    const relevanceFails = selectFilteredResults(stateWith([verdictFilterChanged('FAIL')]));
    expect(relevanceFails.map((r) => r.trace_id)).toEqual(['sample-004', 'sample-006']);

    const groundingFails = selectFilteredResults(
      stateWith([judgeSelected('grounding'), verdictFilterChanged('FAIL')]),
    );
    expect(groundingFails.map((r) => r.trace_id)).toEqual([
      'sample-004',
      'sample-005',
      'sample-006',
    ]);
  });

  it('filters by text across id, input, output, and rationale, case-insensitively', () => {
    const byOutput = selectFilteredResults(stateWith([textFilterChanged('PARIS')]));
    expect(byOutput.map((r) => r.trace_id)).toEqual(['sample-001']);

    const byRationale = selectFilteredResults(
      stateWith([judgeSelected('grounding'), textFilterChanged('chess club')]),
    );
    expect(byRationale.map((r) => r.trace_id)).toEqual(['sample-005']);
  });

  it('combines text and verdict filters', () => {
    const results = selectFilteredResults(
      stateWith([textFilterChanged('capital'), verdictFilterChanged('FAIL')]),
    );
    expect(results.map((r) => r.trace_id)).toEqual(['sample-004']);
  });

  it('summarizes the full report and the filtered view', () => {
    const summary = selectResultsSummary(stateWith([verdictFilterChanged('FAIL')]));
    expect(summary.total).toBe(6);
    expect(summary.passes).toBe(4);
    expect(summary.passRate).toBeCloseTo(0.6667);
    expect(summary.wilson95).toHaveLength(2);
    expect(summary.shown).toBe(2);
    expect(summary.shownPasses).toBe(0);
    expect(summary.shownFails).toBe(2);
  });

  it('returns the selected judge report', () => {
    const judge = selectSelectedJudge(stateWith([judgeSelected('grounding')]));
    expect(judge.label).toBe('GroundingJudge');
    expect(judge.summary.passes).toBe(3);
  });
});
