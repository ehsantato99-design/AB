import { describe, expect, test } from "bun:test";

import type { Project } from "../api/builder";
import { composePreview } from "./compose-preview";

const project = (files: { path: string; content: string }[]): Project => ({
  id: "p1",
  title: "t",
  prompt: "p",
  created_at: "2026-01-01T00:00:00Z",
  files,
});

describe("composePreview", () => {
  test("inlines the stylesheet where the link tag was", () => {
    const html = composePreview(
      project([
        {
          path: "index.html",
          content: "<html><head><link rel=\"stylesheet\" href=\"style.css\"></head><body></body></html>",
        },
        { path: "style.css", content: "body{color:red}" },
      ]),
    );

    expect(html).toContain("<style>\nbody{color:red}\n</style>");
    expect(html).not.toContain("<link");
  });

  test("inlines the script where its tag was, even with a $-shaped body", () => {
    const html = composePreview(
      project([
        {
          path: "index.html",
          content: "<html><body><script src=\"script.js\"></script></body></html>",
        },
        { path: "script.js", content: "const s = '$& $`';" },
      ]),
    );

    expect(html).toContain("<script>\nconst s = '$& $`';\n</script>");
    expect(html).not.toContain("src=");
  });

  test("falls back to head and body when the tags are missing", () => {
    const html = composePreview(
      project([
        { path: "index.html", content: "<html><head></head><body></body></html>" },
        { path: "style.css", content: "a{}" },
        { path: "script.js", content: "b();" },
      ]),
    );

    expect(html).toContain("<style>\na{}\n</style>\n</head>");
    expect(html).toContain("<script>\nb();\n</script>\n</body>");
  });

  test("a missing index.html renders as nothing", () => {
    expect(composePreview(project([{ path: "style.css", content: "a{}" }]))).toBe("");
  });
});
