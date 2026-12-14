import { createFileRoute, redirect } from "@tanstack/react-router";

import { BuilderPage } from "../builder/builder-page";

/** The builder is the app's front door; no starter screen sits in front of it. */
const Home = () => <BuilderPage />;

export const Route = createFileRoute("/")({
  beforeLoad: ({ context }) => {
    const to = context.landingPath();

    if (to !== undefined && to !== "" && to !== "/") {
      // oxlint-disable-next-line typescript/only-throw-error -- TanStack Router's redirect is thrown, by design
      throw redirect({ href: to });
    }
  },
  component: Home,
});
