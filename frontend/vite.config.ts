import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// 開發時把 /api 轉給 FastAPI（port 8000），前端就不用處理跨網域
export default defineConfig({
  plugins: [react()],
  server: {
    host: true, // 讓同一個 Wi-Fi 的手機也能連進來，方便邊煮邊看
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8000",
    },
  },
});
