import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter, Routes, Route } from "react-router-dom";
import {
  QueryClient,
  QueryClientProvider,
} from "@tanstack/react-query";
import axios from "axios";
import App from "./App";
import NavBar from "./components/NavBar";
import ErrorBoundary from "./components/ErrorBoundary";
import AdminPage from "./pages/AdminPage";
import ProvidersPage from "./pages/ProvidersPage";
import NotFound from "./pages/NotFound";
import "./index.css";

const shouldRetry = (failureCount: number, error: Error) => {
  if (axios.isAxiosError(error)) {
    const status = error.response?.status;

    // Never retry client errors (4xx).
    if (status !== undefined && status >= 400 && status < 500) {
      return false;
    }

    // Retry network errors only once.
    if (status === undefined) {
      return failureCount < 1;
    }

    // Do not retry other HTTP errors.
    return false;
  }

  return false;
};

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: shouldRetry,
    },
    mutations: {
      retry: shouldRetry,
    },
  },
});

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <NavBar />
        <ErrorBoundary>
          <Routes>
            <Route path="/" element={<App />} />
            <Route path="/admin" element={<AdminPage />} />
            <Route path="/providers" element={<ProvidersPage />} />
            <Route path="*" element={<NotFound />} />
          </Routes>
        </ErrorBoundary>
      </BrowserRouter>
    </QueryClientProvider>
  </StrictMode>,
);
