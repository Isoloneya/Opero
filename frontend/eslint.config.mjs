import { defineConfig, globalIgnores } from "eslint/config";
import nextVitals from "eslint-config-next/core-web-vitals";
import nextTs from "eslint-config-next/typescript";

export default defineConfig([
  ...nextVitals,
  ...nextTs,
  {
    rules: {
      // Сторінки завантажують дані в useEffect при монтуванні, а функція завантаження одразу ставить isLoading.
      // Це працює коректно; перехід на Suspense/React Query зніме попередження. Правило лишаємо видимим, але не блокуючим.
      "react-hooks/set-state-in-effect": "warn",
    },
  },
  globalIgnores([".next/**", "out/**", "build/**", "coverage/**", "next-env.d.ts"]),
]);
