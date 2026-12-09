# ADR 001: Frontend Testing with Vitest

## Status
Accepted

## Context
The frontend previously had no automated component tests. UI changes were
verified manually, making regressions harder to detect.

The project already uses Vite, so a compatible testing solution is preferred.

## Decision
Use Vitest with React Testing Library for frontend component tests.

- Vitest provides the test runner and integrates with Vite.
- React Testing Library tests components through user-visible behavior.
- jest-dom provides additional DOM matchers.
- jsdom provides a browser-like environment for tests.

## Consequences

### Positive
- Component behavior can be tested automatically.
- Tests run using the existing Vite configuration.
- The setup supports future frontend test coverage.

### Trade-offs
- Additional development dependencies are required.
- Tests need maintenance when component behavior changes.
