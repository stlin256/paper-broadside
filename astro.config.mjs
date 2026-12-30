import react from "@astrojs/react";
import { defineConfig } from "astro/config";
import tailwind from "@tailwindcss/vite";
export default defineConfig({
  integrations: [react()],
  site: "https://stlin256.github.io",
  base: "/paper-broadside/",
  vite: { plugins: [tailwind()] },
});
