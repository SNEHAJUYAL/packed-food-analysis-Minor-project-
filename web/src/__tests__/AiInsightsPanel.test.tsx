import { afterEach, describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import { AiExplanationPanel, LocalAlternativesPanel } from "@/components/AiInsightsPanel";
import { mockFetch } from "./helpers";

afterEach(() => vi.unstubAllGlobals());

describe("AI insight panels", () => {
  it("shows the explanation with its AI label", async () => {
    mockFetch(() => ({
      body: { available: true, model: "gemini-test", cached: false, summary: "Salt is the main concern.",
        caution_for: [{ group: "People with high blood pressure", reason: "The salt light is red." }],
        label: "AI explanation of the stored analysis." },
    }));
    render(<AiExplanationPanel productId={1} />);
    expect(await screen.findByText("Salt is the main concern.")).toBeInTheDocument();
    expect(screen.getByText(/Written by gemini-test/)).toBeInTheDocument();
    expect(screen.getByText(/Not medical advice/)).toBeInTheDocument();
  });

  it("shows the off message when no key is set", async () => {
    mockFetch(() => ({ body: { available: false, message: "AI explanations are off: add GEMINI_API_KEY." } }));
    render(<AiExplanationPanel productId={1} />);
    expect(await screen.findByText(/AI explanations are off/)).toBeInTheDocument();
  });

  it("asks for a region and marks verified and unverified suggestions", async () => {
    const spy = mockFetch((url) => url.includes("/regions")
      ? { body: { regions: ["India", "West Bengal"], ai: {} } }
      : { body: { available: true, region: "West Bengal", web_sources: [{ title: "example.test", url: "https://example.test" }],
          suggestions: [
            { name: "Oats Noodles", brand: "Hill Foods", why: "Less salt.", verified: true, product_id: 7, grade: "B",
              overall: 70, better_than_current: true, found_via: "stored" },
            { name: "Mystery Noodles", brand: "Nowhere", why: "Baked.", verified: false, product_id: null, grade: null,
              overall: null, better_than_current: null, found_via: null },
          ] } });
    render(<LocalAlternativesPanel productId={1} />);
    expect(spy.mock.calls.some(([u]) => String(u).includes("local-alternatives"))).toBe(false);
    fireEvent.change(await screen.findByRole("combobox"), { target: { value: "West Bengal" } });
    fireEvent.click(screen.getByRole("button", { name: "Find suggestions" }));
    expect(await screen.findByText("Hill Foods Oats Noodles")).toBeInTheDocument();
    expect(screen.getByText("Not verified")).toBeInTheDocument();
    expect(screen.getByText(/Our own score is higher/)).toBeInTheDocument();
    expect(spy.mock.calls.some(([u]) => String(u).includes("region=West+Bengal"))).toBe(true);
  });

  it("labels AI ideas found without web search", async () => {
    mockFetch((url) => url.includes("/regions")
      ? { body: { regions: ["India"], ai: {} } }
      : { body: { available: true, grounded: false, message: "Web search was not available, so these are AI ideas without web sources.",
          suggestions: [{ name: "Millet Noodles", brand: "Slurrp Farm", why: "Made with millet.", verified: false, idea_only: true,
            product_id: null, grade: null, overall: null, better_than_current: null, found_via: null }] } });
    render(<LocalAlternativesPanel productId={1} />);
    fireEvent.click(await screen.findByRole("button", { name: "Find suggestions" }));
    expect(await screen.findByText("AI idea · not verified")).toBeInTheDocument();
    expect(screen.getByText(/Web search was not available/)).toBeInTheDocument();
  });
});
