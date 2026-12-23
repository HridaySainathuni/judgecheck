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
    expect(screen.getByText(/no traces match/i)).toBeInTheDocument();
  });
});
