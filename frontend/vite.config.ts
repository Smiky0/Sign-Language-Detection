import { defineConfig, loadEnv } from "vite";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig(({ mode }) => {
    const env = loadEnv(mode, ".", "");
    const backendTarget =
        env.VITE_BACKEND_HTTP_URL ?? "http://127.0.0.1:8010";

    return {
        plugins: [tailwindcss()],
        server: {
            host: "0.0.0.0",
            port: 5173,
            allowedHosts: true,
            proxy: {
                "/predict": {
                    target: backendTarget,
                    ws: true,
                    changeOrigin: true,
                },
                "/health": {
                    target: backendTarget,
                    changeOrigin: true,
                },
            },
        },
    };
});
