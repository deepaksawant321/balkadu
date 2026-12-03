import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { Picture } from "./Picture";

afterEach(cleanup);

describe("Picture", () => {
  it("draws a bar model with a text alternative and its caption", () => {
    render(<Picture spec={{ template: "bar_model", bars: [{ label: "1/3", parts: 3, filled: 1 }, { label: "1/4", parts: 4, filled: 1 }], caption: "Same size bars." }} />);
    screen.getByRole("img", { name: "1/3: 1 of 3 parts; 1/4: 1 of 4 parts" });
    screen.getByText("Same size bars.");
  });

  it("draws a number line that says what it highlights", () => {
    render(<Picture spec={{ template: "number_line", min: 0, max: 1, step: 0.25, marks: [], highlight: [0.5], caption: "Halves." }} />);
    screen.getByRole("img", { name: /from 0 to 1, highlighting 0.5/ });
  });

  it("draws a table with column headers", () => {
    render(<Picture spec={{ template: "comparison_table", columns: ["Plant", "Animal"], rows: [["Makes food", "Eats food"]], caption: "" }} />);
    screen.getByRole("columnheader", { name: "Plant" });
    screen.getByRole("cell", { name: "Eats food" });
  });

  it("lists a flowchart's steps in order, and a timeline's events", () => {
    const { unmount } = render(<Picture spec={{ template: "flowchart", steps: ["Evaporation", "Condensation"], caption: "" }} />);
    expect(screen.getAllByRole("listitem").map((l) => l.textContent)).toEqual(["Evaporation", "Condensation"]);
    unmount();
    render(<Picture spec={{ template: "timeline", events: [{ when: "1674", what: "Coronation" }, { when: "1680", what: "Passing" }], caption: "" }} />);
    screen.getByText("1674");
    screen.getByText("Passing");
  });

  it("lists the parts of a labelled diagram", () => {
    render(<Picture spec={{ template: "labelled_diagram", base: "plant", labels: ["Root", "Leaf"], caption: "" }} />);
    screen.getByText("A plant");
    screen.getByText("Leaf");
  });
});
