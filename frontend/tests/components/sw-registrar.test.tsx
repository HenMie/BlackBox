import { afterEach, describe, expect, it, vi } from "vitest";
import { render, waitFor } from "@testing-library/react";
import { ServiceWorkerRegistrar } from "@/components/sw-registrar";

function restoreOwnProperty(target: object, key: string, descriptor?: PropertyDescriptor) {
  if (descriptor) {
    Object.defineProperty(target, key, descriptor);
    return;
  }
  Reflect.deleteProperty(target, key);
}

describe("ServiceWorkerRegistrar", () => {
  const originalServiceWorker = Object.getOwnPropertyDescriptor(navigator, "serviceWorker");
  const originalCaches = Object.getOwnPropertyDescriptor(window, "caches");

  afterEach(() => {
    vi.restoreAllMocks();
    vi.unstubAllEnvs();
    restoreOwnProperty(navigator, "serviceWorker", originalServiceWorker);
    restoreOwnProperty(window, "caches", originalCaches);
  });

  it("logs service worker cleanup failures outside production", async () => {
    const error = new Error("cleanup blocked");
    const consoleError = vi.spyOn(console, "error").mockImplementation(() => {});

    Object.defineProperty(navigator, "serviceWorker", {
      configurable: true,
      value: {
        getRegistrations: vi.fn().mockRejectedValue(error),
      },
    });
    Object.defineProperty(window, "caches", {
      configurable: true,
      value: {
        keys: vi.fn().mockResolvedValue([]),
        delete: vi.fn(),
      },
    });

    render(<ServiceWorkerRegistrar />);

    await waitFor(() => {
      expect(consoleError).toHaveBeenCalledWith(
        "Service worker unregister failed",
        error,
      );
    });
  });

  it("logs production registration failures", async () => {
    vi.stubEnv("NODE_ENV", "production");
    const error = new Error("registration blocked");
    const consoleError = vi.spyOn(console, "error").mockImplementation(() => {});
    const register = vi.fn().mockRejectedValue(error);

    Object.defineProperty(navigator, "serviceWorker", {
      configurable: true,
      value: { register },
    });

    render(<ServiceWorkerRegistrar />);

    await waitFor(() => {
      expect(register).toHaveBeenCalledWith("/sw.js");
    });
    await waitFor(() => {
      expect(consoleError).toHaveBeenCalledWith(
        "Service worker registration failed",
        error,
      );
    });
  });
});
