import { configureStore } from '@reduxjs/toolkit';
import tracesReducer from './features/traces/tracesSlice.js';

export function makeStore() {
  return configureStore({
    reducer: { traces: tracesReducer },
  });
}

export const store = makeStore();
