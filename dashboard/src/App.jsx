import { useDispatch, useSelector } from 'react-redux';
import {
  filtersCleared,
  judgeSelected,
  selectFilteredResults,
  selectJudges,
  selectReport,
  selectResultsSummary,
  selectSelectedJudgeId,
  selectTextFilter,
  selectVerdictFilter,
  textFilterChanged,
  verdictFilterChanged,
} from './features/traces/tracesSlice.js';

function formatPassRate(passRate) {
  return passRate === null ? 'n/a' : `${(passRate * 100).toFixed(1)}%`;
}

export default function App() {
  const dispatch = useDispatch();
  const report = useSelector(selectReport);
  const judges = useSelector(selectJudges);
  const selectedJudgeId = useSelector(selectSelectedJudgeId);
  const textFilter = useSelector(selectTextFilter);
  const verdictFilter = useSelector(selectVerdictFilter);
  const results = useSelector(selectFilteredResults);
  const summary = useSelector(selectResultsSummary);

  return (
    <main>
      <h1>judgecheck dashboard</h1>
      {report.sample && <p role="note">{report.label}</p>}

      <section aria-labelledby="filters-heading">
        <h2 id="filters-heading">Filters</h2>
        <label htmlFor="judge-select">
          Judge{' '}
          <select
            id="judge-select"
            value={selectedJudgeId ?? ''}
            onChange={(event) => dispatch(judgeSelected(event.target.value))}
          >
            {judges.map((judge) => (
              <option key={judge.id} value={judge.id}>
                {judge.label}
              </option>
            ))}
          </select>
        </label>{' '}
        <label htmlFor="trace-search">
          Search traces{' '}
          <input
            id="trace-search"
            type="search"
            value={textFilter}
            onChange={(event) => dispatch(textFilterChanged(event.target.value))}
            placeholder="trace id, input, output, rationale"
            aria-describedby="trace-search-hint"
          />
        </label>{' '}
        <span id="trace-search-hint">
          Matches trace id, input, output, and rationale.
        </span>{' '}
        <label htmlFor="verdict-select">
          Verdict{' '}
          <select
            id="verdict-select"
            value={verdictFilter}
            onChange={(event) => dispatch(verdictFilterChanged(event.target.value))}
          >
            <option value="ALL">All</option>
            <option value="PASS">PASS</option>
            <option value="FAIL">FAIL</option>
          </select>
        </label>{' '}
        <button type="button" onClick={() => dispatch(filtersCleared())}>
          Clear filters
        </button>
      </section>

      <section aria-labelledby="summary-heading">
        <h2 id="summary-heading">Summary</h2>
        <ul>
          <li>Total traces: {summary.total}</li>
          <li>Passes: {summary.passes}</li>
          <li>Pass rate: {formatPassRate(summary.passRate)}</li>
          <li>
            Wilson 95% interval:{' '}
            {summary.wilson95
              ? `${summary.wilson95[0].toFixed(3)} – ${summary.wilson95[1].toFixed(3)}`
              : 'n/a'}
          </li>
          <li aria-live="polite">
            Showing {summary.shown} of {summary.total} traces ({summary.shownPasses} PASS,{' '}
            {summary.shownFails} FAIL)
          </li>
        </ul>
      </section>

      <section aria-labelledby="traces-heading">
        <h2 id="traces-heading">Traces</h2>
        {results.length === 0 ? (
          <div role="status">
            <p>No traces match the current filters.</p>
            <p>Try a different search or verdict, or clear the filters to see every trace.</p>
            <button type="button" onClick={() => dispatch(filtersCleared())}>
              Clear filters and show all traces
            </button>
          </div>
        ) : (
          <table>
            <caption>
              Traces for the selected judge matching the current filters
            </caption>
            <thead>
              <tr>
                <th scope="col">Trace id</th>
                <th scope="col">Verdict</th>
                <th scope="col">Input</th>
                <th scope="col">Output</th>
                <th scope="col">Rationale</th>
              </tr>
            </thead>
            <tbody>
              {results.map((result) => (
                <tr key={result.trace_id}>
                  <td>{result.trace_id}</td>
                  <td>{result.verdict}</td>
                  <td>{result.input}</td>
                  <td>{result.output || '(empty)'}</td>
                  <td>{result.rationale}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </main>
  );
}
