import { initializeApp } from "firebase/app";
import { getAnalytics } from "firebase/analytics";
import { getAuth, GoogleAuthProvider } from "firebase/auth";

function envValue(name) {
  const value = import.meta.env[name];
  return typeof value === "string" ? value.trim() : "";
}

const firebaseConfig = {
  apiKey: envValue("VITE_FIREBASE_API_KEY"),
  authDomain: envValue("VITE_FIREBASE_AUTH_DOMAIN"),
  projectId: envValue("VITE_FIREBASE_PROJECT_ID"),
  storageBucket: envValue("VITE_FIREBASE_STORAGE_BUCKET"),
  messagingSenderId: envValue("VITE_FIREBASE_MESSAGING_SENDER_ID"),
  appId: envValue("VITE_FIREBASE_APP_ID"),
  measurementId: envValue("VITE_FIREBASE_MEASUREMENT_ID") || undefined,
};

export const firebaseProjectId = firebaseConfig.projectId;

const hasFirebaseWebConfig = Boolean(
  firebaseConfig.apiKey
  && firebaseConfig.authDomain
  && firebaseConfig.projectId
  && firebaseConfig.appId
);

let authInstance = null;
let analyticsInstance = null;
let googleProviderInstance = null;

if (hasFirebaseWebConfig) {
  try {
    const app = initializeApp(firebaseConfig);
    authInstance = getAuth(app);
    analyticsInstance = firebaseConfig.measurementId ? getAnalytics(app) : null;
    googleProviderInstance = new GoogleAuthProvider();
    googleProviderInstance.setCustomParameters({ prompt: "select_account" });
  } catch (error) {
    console.error(
      `Firebase web app config is invalid for project ${firebaseConfig.projectId || "(missing)"}.`,
      error,
    );
  }
} else {
  console.warn(
    "Firebase web app is not configured. Set VITE_FIREBASE_* environment variables.",
  );
}

export const isFirebaseConfigured = Boolean(authInstance);
export const analytics = analyticsInstance;
export const auth = authInstance;
export const googleProvider = googleProviderInstance;
