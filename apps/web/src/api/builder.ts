import { z } from "zod";

import { env } from "../env";

// The generated hey-api client speaks for the spec-driven endpoints; the builder's endpoints are
// called here, with the same base URL and the same refusal shape, until they join the spec.
const BASE = `${env.VITE_API_URL.replace(/\/+$/u, "")}/api/v1/projects`;

const projectFileSchema = z.object({
  path: z.string(),
  content: z.string(),
});

export const projectSchema = z.object({
  id: z.string(),
  title: z.string(),
  prompt: z.string(),
  created_at: z.string(),
  files: z.array(projectFileSchema),
});

export type Project = z.infer<typeof projectSchema>;
export type ProjectFile = z.infer<typeof projectFileSchema>;

const projectSummarySchema = projectSchema
  .omit({ files: true })
  .extend({ paths: z.array(z.string()) });

export type ProjectSummary = z.infer<typeof projectSummarySchema>;

const refusalDetail = z.object({ detail: z.string() });

const REQUEST_FAILED = "درخواست ناموفق بود. اتصال را بررسی کنید و دوباره تلاش کنید.";

async function request<T>(path: string, schema: z.ZodType<T>, init?: RequestInit): Promise<T> {
  let response: Response;

  try {
    response = await fetch(`${BASE}${path}`, {
      headers: { Accept: "application/json" },
      ...init,
    });
  } catch {
    throw new Error(REQUEST_FAILED);
  }

  if (!response.ok) {
    const body: unknown = await response.json().catch(() => undefined);
    const detail = refusalDetail.safeParse(body);
    throw new Error(detail.success && detail.data.detail ? detail.data.detail : REQUEST_FAILED);
  }

  return schema.parse(await response.json());
}

/** One generation round trip; the server answers with the finished site, or a Persian refusal. */
export const generateProject = (prompt: string, style: string): Promise<Project> =>
  request(
    "",
    projectSchema,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ prompt, style }),
    },
  );

export const listProjects = (): Promise<ProjectSummary[]> => request("", z.array(projectSummarySchema));

export const getProject = (id: string): Promise<Project> => request(`/${id}`, projectSchema);

/** The zip download; an anchor with `download` fetches it, so the browser handles the file. */
export const projectZipUrl = (id: string): string => `${BASE}/${id}/zip`;
