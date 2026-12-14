import type { Project } from "../api/builder";

const replace = (value: string, pattern: RegExp, build: () => string): string =>
  value.replace(pattern, () => build());

/**
 * The site the preview iframe shows: `style.css` and `script.js` inlined into `index.html`, so the
 * generated files run exactly as downloaded, but from one document with no same-origin needs.
 */
export const composePreview = (project: Project): string => {
  const file = (path: string): string | undefined =>
    project.files.find((candidate) => candidate.path === path)?.content;

  let html = file("index.html") ?? "";
  const css = file("style.css");
  const js = file("script.js");

  if (css !== undefined) {
    html = /<link[^>]*style\.css[^>]*>/i.test(html)
      ? replace(html, /<link[^>]*style\.css[^>]*>/i, () => `<style>\n${css}\n</style>`)
      : replace(html, /<\/head>/i, () => `<style>\n${css}\n</style>\n</head>`);
  }

  if (js !== undefined) {
    const inline = `<script>\n${js}\n</script>`;
    html = /<script[^>]*script\.js[^>]*>\s*<\/script>/i.test(html)
      ? replace(html, /<script[^>]*script\.js[^>]*>\s*<\/script>/i, () => inline)
      : replace(html, /<\/body>/i, () => `${inline}\n</body>`);
  }

  return html;
};
