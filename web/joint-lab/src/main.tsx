import React from "react";
import ReactDOM from "react-dom/client";
import { MantineProvider, createTheme } from "@mantine/core";
import "@mantine/core/styles.css";
import "./studio/tokens.css";
import "./styles.css";
import "./studio/studio.css";
import App from "./App";
const theme = createTheme({
  primaryColor: "teal",
  fontFamily: "Inter, Segoe UI, system-ui, sans-serif",
  defaultRadius: "md",
  colors: {
    // Thang xám ánh xanh cho dark mode, cùng tông với khung Studio (#182026). Trước đây Mantine dùng xám trung tính
    // mặc định (#2e2e2e, #3b3b3b...) lẫn với nền xanh-xám nên ô nhập, bảng và menu lệch màu, chữ phụ thiếu tương phản.
    // 0 chữ chính · 2 chữ phụ (dimmed) · 3 placeholder · 4 viền · 5 hover · 6 nền ô nhập / nút default · 7 nền trang
    dark: ["#e3e9ee", "#c4cfd8", "#a3b1bc", "#7d8e9a", "#34424c", "#26323b", "#1c252c", "#111619", "#0d1215", "#080b0d"],
    teal: [
      "#e6fcf4",
      "#c3f4e2",
      "#a0ecd0",
      "#7ee4be",
      "#5bdcad",
      "#3dd39c",
      "#2bb984",
      "#20956a",
      "#167350",
      "#0a5138",
    ],
  },
  components: {
    Button: { defaultProps: { fw: 600 } },
    // Badge mặc định IN HOA + giãn chữ: nhiều badge nhỏ in hoa làm giao diện ồn, khó đọc tiếng Việt có dấu
    Badge: { styles: { root: { textTransform: "none", letterSpacing: 0, fontWeight: 600 } } },
    NumberInput: {
      defaultProps: { size: "sm", clampBehavior: "strict", decimalScale: 1 },
    },
    Input: { styles: { input: { fontVariantNumeric: "tabular-nums" } } },
  },
});
ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <MantineProvider theme={theme} defaultColorScheme="dark">
      <App />
    </MantineProvider>
  </React.StrictMode>,
);
