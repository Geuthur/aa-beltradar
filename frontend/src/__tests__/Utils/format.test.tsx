// Third Party
import { describe, expect, it } from "vitest";

// AA Belt Radar
import { formatEta, renderHtml } from "@/Utils/format";

describe("format utils", () => {
  describe("formatEta", () => {
    it("returns N/A for missing or invalid dates", () => {
      expect(formatEta(null)).toBe("N/A");
      expect(formatEta("not-a-date")).toBe("N/A");
    });

    it("returns doneLabel when the ETA date is in the past", () => {
      const pastDate = new Date(Date.now() - 10000);
      expect(formatEta(pastDate, "Done")).toBe("Done");
      expect(formatEta(pastDate, "Fertig")).toBe("Fertig");
    });

    it("returns relative time when the ETA date is in the future", () => {
      const formatted = formatEta(new Date(Date.now() + 60 * 60 * 1000), "Done");
      expect(formatted).not.toBe("Done");
      expect(formatted).not.toBe("N/A");
    });
  });

  describe("renderHtml", () => {
    it("returns a React element with dangerouslySetInnerHTML", () => {
      const element = renderHtml("<strong>Test</strong>");
      expect(element.props.dangerouslySetInnerHTML).toEqual({ __html: "<strong>Test</strong>" });
    });
  });
});
