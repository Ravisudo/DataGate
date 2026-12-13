import "@testing-library/jest-dom";

// ResizeObserver polyfill for Recharts inside jsdom tests
class ResizeObserverMock {
  observe() {}
  unobserve() {}
  disconnect() {}
}
globalThis.ResizeObserver = ResizeObserverMock as unknown as typeof ResizeObserver;
