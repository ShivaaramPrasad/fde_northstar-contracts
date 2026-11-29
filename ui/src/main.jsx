import React from "react";
import { createRoot } from "react-dom/client";
import { BrowserRouter } from "react-router-dom";
import "bootstrap/dist/css/bootstrap.min.css";
import "antd/dist/antd.min.css";
import "./styles.css";
import { ConfigProvider, message } from "antd";
import App from "./App.jsx";

message.config({ duration: 4, maxCount: 2 });

createRoot(document.getElementById("root")).render(<ConfigProvider form={{ scrollToFirstError: true }}><BrowserRouter><App /></BrowserRouter></ConfigProvider>);
