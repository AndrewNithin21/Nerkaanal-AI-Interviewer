import { render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { cleanup } from "@testing-library/react";

import Page from "@/app/page";

afterEach(cleanup);

test("landing page shows the product promise and a demo call to action", () => {
  render(<Page />);

  expect(
    screen.getByRole("heading", { level: 1, name: /interviews that show their work/i }),
  ).toBeDefined();
  expect(screen.getByText("நேர்காணல்")).toBeDefined();
  expect(screen.getByRole("link", { name: /try a 5-min interview/i })).toBeDefined();
});
