import { fireEvent, render, screen } from "@testing-library/react";
import App from "./App";
import report from "../public/data/report.json";

afterEach(() => vi.restoreAllMocks());

describe("console", () => {
  it("loads, then shows value, weeks, calibration, categories and levers", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(JSON.stringify(report)));
    render(<App />);
    expect(screen.getByRole("status")).toBeTruthy();
    expect(await screen.findByRole("group", { name: "Smoothing" })).toBeTruthy();
    expect(screen.getByText("Does 60% mean 60%?")).toBeTruthy();
    expect(screen.getByText("Which disputes get fought")).toBeTruthy();
    expect(screen.getByText("What each piece is worth")).toBeTruthy();
    const raw = screen.getByRole("button", { name: "Each week" });
    fireEvent.click(raw);
    expect(raw.getAttribute("aria-pressed")).toBe("true");
  });

  it("says what to do when results are missing", async () => {
    vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response("x", { status: 404 }));
    render(<App />);
    expect((await screen.findByRole("alert")).textContent).toMatch(/returned 404/);
  });
});
