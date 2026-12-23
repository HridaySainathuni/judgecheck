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

      <section aria-label="Filters">
        <label>
          Judge{' '}
          <select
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
        <label>
          Search traces{' '}
          <input
            type="search"
            value={textFilter}
            onChange={(event) => dispatch(textFilterChanged(event.target.value))}
            placeholder="trace id, input, output, rationale"
          />
        </label>{' '}
        <label>
          Verdict{' '}
          <select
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

      <section aria-label="Results summary">
        <h2>Summary</h2>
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
          <li>
            Showing {summary.shown} of {summary.total} traces ({summary.shownPasses} PASS,{' '}
            {summary.shownFails} FAIL)
          </li>
        </ul>
      </section>

      <section aria-label="Traces">
        <h2>Traces</h2>
        {results.length === 0 ? (
          <p>No traces match the current filters.</p>
        ) : (
          <table>
            <thead>
              <tr>
                <th>Trace id</th>
                <th>Verdict</th>
                <th>Input</th>
                <th>Output</th>
                <th>Rationale</th>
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
