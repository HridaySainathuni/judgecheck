import { fireEvent, render, screen } from '@testing-library/react';
import { Provider } from 'react-redux';
import { describe, expect, it } from 'vitest';
import App from './App.jsx';
import { makeStore } from './store.js';

function renderApp() {
  return render(
    <Provider store={makeStore()}>
      <App />
    </Provider>,
  );
}

describe('dashboard', () => {
  it('shows the sample label, summary, and all sample traces', () => {
    renderApp();
    expect(screen.getByRole('note')).toHaveTextContent(/sample data/i);
    expect(screen.getByText('Total traces: 6')).toBeInTheDocument();
    expect(screen.getByText('Pass rate: 66.7%')).toBeInTheDocument();
    expect(screen.getByText('sample-001')).toBeInTheDocument();
    expect(screen.getByText('sample-006')).toBeInTheDocument();
    expect(screen.getByText(/showing 6 of 6 traces \(4 pass, 2 fail\)/i)).toBeInTheDocument();
  });

  it('filters traces by search text and verdict through Redux state', () => {
    renderApp();
    fireEvent.change(screen.getByLabelText(/search traces/i), {
      target: { value: 'capital' },
    });
    expect(screen.getByText('sample-001')).toBeInTheDocument();
    expect(screen.getByText('sample-004')).toBeInTheDocument();
    expect(screen.queryByText('sample-002')).not.toBeInTheDocument();

    fireEvent.change(screen.getByLabelText(/verdict/i), { target: { value: 'FAIL' } });
    expect(screen.queryByText('sample-001')).not.toBeInTheDocument();
    expect(screen.getByText('sample-004')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /clear filters/i }));
    expect(screen.getByText('sample-002')).toBeInTheDocument();
  });

  it('switches judge and updates the summary', () => {
    renderApp();
    fireEvent.change(screen.getByLabelText(/judge/i), {
      target: { value: 'grounding' },
    });
    expect(screen.getByText('Passes: 3')).toBeInTheDocument();
    expect(screen.getByText('Pass rate: 50.0%')).toBeInTheDocument();
    expect(screen.getByText(/adds 'chess club'/i)).toBeInTheDocument();
  });

  it('shows an empty state when nothing matches', () => {
    renderApp();
    fireEvent.change(screen.getByLabelText(/search traces/i), {
      target: { value: 'no such trace' },
    });
    const emptyState = screen.getByRole('status');
    expect(emptyState).toHaveTextContent(/no traces match the current filters/i);
    expect(emptyState).toHaveTextContent(/clear the filters/i);
    expect(screen.queryByRole('table')).not.toBeInTheDocument();
    expect(screen.queryByText('sample-001')).not.toBeInTheDocument();
    expect(
      screen.getByText(/showing 0 of 6 traces \(0 pass, 0 fail\)/i),
    ).toBeInTheDocument();
  });

  it('clears filters from the empty state and restores every trace', () => {
    renderApp();
    fireEvent.change(screen.getByLabelText(/search traces/i), {
      target: { value: 'no such trace' },
    });
    fireEvent.change(screen.getByLabelText(/verdict/i), { target: { value: 'FAIL' } });
    expect(screen.getByRole('status')).toBeInTheDocument();

    fireEvent.click(
      screen.getByRole('button', { name: /clear filters and show all traces/i }),
    );
    expect(screen.queryByRole('status')).not.toBeInTheDocument();
    expect(screen.getByLabelText(/search traces/i)).toHaveValue('');
    expect(screen.getByLabelText(/verdict/i)).toHaveValue('ALL');
    expect(screen.getByText('sample-001')).toBeInTheDocument();
    expect(screen.getByText('sample-006')).toBeInTheDocument();
    expect(screen.getByText(/showing 6 of 6 traces/i)).toBeInTheDocument();
  });

  it('labels every filter control and the traces table for assistive tech', () => {
    renderApp();
    expect(screen.getByLabelText(/judge/i)).toBeInTheDocument();
    expect(screen.getByLabelText(/search traces/i)).toHaveAccessibleDescription(
      /matches trace id, input, output, and rationale/i,
    );
    expect(screen.getByLabelText(/verdict/i)).toBeInTheDocument();
    expect(screen.getByRole('region', { name: /filters/i })).toBeInTheDocument();
    expect(screen.getByRole('region', { name: /summary/i })).toBeInTheDocument();
    expect(screen.getByRole('region', { name: /traces/i })).toBeInTheDocument();
    expect(
      screen.getByRole('table', {
        name: /traces for the selected judge matching the current filters/i,
      }),
    ).toBeInTheDocument();
    for (const heading of ['Trace id', 'Verdict', 'Input', 'Output', 'Rationale']) {
      expect(screen.getByRole('columnheader', { name: heading })).toHaveAttribute(
        'scope',
        'col',
      );
    }
  });
});

describe('loading a real report file', () => {
  const exportedReport = {
    schema: 'judgecheck.report',
    schema_version: 1,
    sample: false,
    judges: [
      {
        id: 'relevance',
        label: 'RelevanceJudge',
        summary: { total: 1, passes: 1, pass_rate: 1, wilson_95: [0.207, 1] },
        results: [
          {
            trace_id: 'real-1',
            verdict: 'PASS',
            rationale: 'Answers the question.',
            input: 'Capital?',
            output: 'Paris.',
            model: 'some-model',
          },
        ],
      },
    ],
  };

  it('loads an exported JSON report through the file input', async () => {
    renderApp();
    const file = new File([JSON.stringify(exportedReport)], 'report.json', {
      type: 'application/json',
    });
    fireEvent.change(screen.getByLabelText(/load report json/i), {
      target: { files: [file] },
    });

    expect(await screen.findByText('real-1')).toBeInTheDocument();
    expect(screen.getByRole('note')).toHaveTextContent(/loaded report file/i);
    expect(screen.getByRole('note')).not.toHaveTextContent(/sample data/i);
    expect(screen.getByText('Total traces: 1')).toBeInTheDocument();
    expect(screen.queryByText('sample-001')).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /back to sample data/i }));
    expect(screen.getByText('sample-001')).toBeInTheDocument();
    expect(screen.getByRole('note')).toHaveTextContent(/sample data/i);
  });

  it('shows an error and keeps the sample for an invalid file', async () => {
    renderApp();
    const file = new File(['not json'], 'report.json', {
      type: 'application/json',
    });
    fireEvent.change(screen.getByLabelText(/load report json/i), {
      target: { files: [file] },
    });

    expect(await screen.findByRole('alert')).toHaveTextContent(/could not be read/i);
    expect(screen.getByText('sample-001')).toBeInTheDocument();
  });
});
