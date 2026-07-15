import { configureStore, createSlice } from "@reduxjs/toolkit";
import { useDispatch, useSelector } from "react-redux";

// --- Default form values ---
const initialFormState = {
  hcpName: "",
  hcpSpecialty: "",
  clinicName: "",
  location: "",
  date: new Date().toISOString().split("T")[0],
  sentiment: "",
  productsDiscussed: [],
  summary: "",
  materialsShared: [],
  followUpDate: "",
  nextAction: "",
};

// --- Default chat values ---
const initialChatState = {
  messages: [
    {
      role: "assistant",
      content:
        "Hello! I am your AI CRM Assistant. Tell me about your HCP interaction and I will automatically extract the details and log it for you.",
    },
  ],
  status: "idle", // "idle" or "loading"
  error: null,
};

// --- Default CRM settings ---
const initialCrmState = {
  groqApiKey: localStorage.getItem("groq_api_key") || "",
  useMock: localStorage.getItem("use_mock") !== "false", // defaults to true
  savedLogs: [],
  loadingLogs: false,
};

// --- Form slice: manages the HCP interaction form data ---
const formSlice = createSlice({
  name: "form",
  initialState: initialFormState,
  reducers: {
    // Replace the whole form with new data from the AI
    setFormState: (state, action) => {
      return { ...state, ...action.payload };
    },
    // Clear the form back to defaults
    clearForm: () => {
      return { ...initialFormState, date: new Date().toISOString().split("T")[0] };
    },
  },
});

// --- Chat slice: manages chat messages and loading state ---
const chatSlice = createSlice({
  name: "chat",
  initialState: initialChatState,
  reducers: {
    addMessage: (state, action) => {
      state.messages.push(action.payload);
    },
    setChatStatus: (state, action) => {
      state.status = action.payload;
    },
    setChatError: (state, action) => {
      state.error = action.payload;
    },
    clearChat: (state) => {
      // Reset to just the welcome message
      state.messages = [initialChatState.messages[0]];
    },
  },
});

// --- CRM slice: manages API key, mock mode, and saved logs ---
const crmSlice = createSlice({
  name: "crm",
  initialState: initialCrmState,
  reducers: {
    setGroqApiKey: (state, action) => {
      state.groqApiKey = action.payload;
      localStorage.setItem("groq_api_key", action.payload);
    },
    setUseMock: (state, action) => {
      state.useMock = action.payload;
      localStorage.setItem("use_mock", action.payload.toString());
    },
    setSavedLogs: (state, action) => {
      state.savedLogs = action.payload;
    },
    addSavedLog: (state, action) => {
      // Add new log to the top of the list
      state.savedLogs.unshift(action.payload);
    },
    setLoadingLogs: (state, action) => {
      state.loadingLogs = action.payload;
    },
  },
});

// --- Build the store ---
export const store = configureStore({
  reducer: {
    form: formSlice.reducer,
    chat: chatSlice.reducer,
    crm: crmSlice.reducer,
  },
});

// Export actions so components can dispatch them
export const { setFormState, clearForm } = formSlice.actions;
export const { addMessage, setChatStatus, setChatError, clearChat } = chatSlice.actions;
export const { setGroqApiKey, setUseMock, setSavedLogs, addSavedLog, setLoadingLogs } = crmSlice.actions;

// Simple hooks — use these in every component instead of raw useDispatch/useSelector
export const useAppDispatch = () => useDispatch();
export const useAppSelector = useSelector;
