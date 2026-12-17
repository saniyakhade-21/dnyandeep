import { initializeApp } from "https://www.gstatic.com/firebasejs/13.5.0/firebase-app.js";
import {
  createUserWithEmailAndPassword,
  getAuth,
  GoogleAuthProvider,
  RecaptchaVerifier,
  sendEmailVerification,
  signInWithPhoneNumber,
  signInWithEmailAndPassword,
  signInWithPopup,
  signOut,
} from "https://www.gstatic.com/firebasejs/13.5.0/firebase-auth.js";

const config = JSON.parse(document.querySelector("#firebase-web-config").textContent);
const auth = getAuth(initializeApp(config));
const emailInput = document.querySelector("#student-email");
const passwordInput = document.querySelector("#student-password");
const phoneInput = document.querySelector("#student-phone");
const otpInput = document.querySelector("#student-otp");
const otpEntry = document.querySelector("#student-otp-entry");
otpInput.required = false;
const status = document.querySelector("#student-auth-status");
const csrfToken = document.querySelector("#student-csrf-token").value;
const otpButtons = [
  document.querySelector("#student-send-otp"),
  document.querySelector("#student-verify-otp"),
];
const buttons = [
  document.querySelector("#student-email-form button"),
  ...otpButtons,
  document.querySelector("#student-register"),
  document.querySelector("#student-google"),
];
let busy = false;
let confirmationResult;
let recaptchaVerifier;

function showStatus(message, isError = false) {
  status.textContent = message;
  status.classList.toggle("error", isError);
}

function firebaseErrorMessage(error) {
  const messages = {
    "auth/email-already-in-use": "या ईमेलसाठी खाते आधीच आहे. लॉगिन करा.",
    "auth/invalid-credential": "ईमेल किंवा पासवर्ड चुकीचा आहे.",
    "auth/operation-not-allowed": "Firebase मध्ये हा लॉगिन प्रकार सुरू केलेला नाही.",
    "auth/unauthorized-domain": "Firebase Authentication मध्ये या वेबसाइटचा domain जोडणे आवश्यक आहे.",
    "auth/too-many-requests": "खूप प्रयत्न झाले आहेत. Firebase ने तात्पुरते थांबवले आहे; काही वेळ थांबून पुन्हा प्रयत्न करा.",
    "auth/weak-password": "कृपया अधिक मजबूत पासवर्ड वापरा.",
    "auth/popup-closed-by-user": "Google लॉगिन पूर्ण झाले नाही. पुन्हा प्रयत्न करा.",
    "auth/invalid-phone-number": "देश कोडसह योग्य मोबाईल नंबर टाका. उदा. +919876543210.",
    "auth/missing-phone-number": "मोबाईल नंबर टाका.",
    "auth/captcha-check-failed": "CAPTCHA पडताळणी अयशस्वी झाली. पुन्हा प्रयत्न करा.",
    "auth/invalid-verification-code": "OTP चुकीचा आहे. पुन्हा तपासा.",
    "auth/code-expired": "OTP ची मुदत संपली. नवीन OTP मागवा.",
    "auth/quota-exceeded": "OTP पाठवण्याची मर्यादा पूर्ण झाली. काही वेळाने पुन्हा प्रयत्न करा.",
  };
  return messages[error.code] || error.message || "लॉगिन पूर्ण होऊ शकले नाही.";
}

async function withBusy(action) {
  if (busy) return;
  busy = true;
  buttons.forEach((button) => { button.disabled = true; });
  showStatus("");
  try {
    await action();
  } catch (error) {
    showStatus(firebaseErrorMessage(error), true);
  } finally {
    busy = false;
    buttons.forEach((button) => { button.disabled = false; });
  }
}

async function createWebsiteSession(user) {
  if (user.providerData.some(({ providerId }) => providerId !== "phone") && !user.emailVerified) {
    await signOut(auth);
    showStatus("तुमचे ईमेल अद्याप पडताळलेले नाही. खाते तयार करताना आलेल्या पडताळणी ईमेलमधील दुवा उघडा.", true);
    return;
  }

  const response = await fetch("/account/student-session", {
    method: "POST",
    credentials: "same-origin",
    headers: {
      "Content-Type": "application/json",
      "X-CSRFToken": csrfToken,
    },
    body: JSON.stringify({ id_token: await user.getIdToken(true) }),
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || "विद्यार्थी लॉगिन अयशस्वी झाले.");
  window.location.assign(result.redirect_url);
}

function getRecaptchaVerifier() {
  if (!recaptchaVerifier) {
    recaptchaVerifier = new RecaptchaVerifier(auth, "student-recaptcha", {
      size: "normal",
      "expired-callback": () => showStatus("CAPTCHA ची मुदत संपली. पुन्हा पडताळणी करा.", true),
    });
  }
  return recaptchaVerifier;
}

document.querySelector("#student-email-form").addEventListener("submit", (event) => {
  event.preventDefault();
  withBusy(async () => {
    const credential = await signInWithEmailAndPassword(auth, emailInput.value.trim(), passwordInput.value);
    await createWebsiteSession(credential.user);
  });
});

document.querySelector("#student-phone-form").addEventListener("submit", (event) => {
  event.preventDefault();
  withBusy(async () => {
    confirmationResult = await signInWithPhoneNumber(
      auth,
      phoneInput.value.trim(),
      getRecaptchaVerifier(),
    );
    otpEntry.hidden = false;
    otpInput.required = true;
    otpInput.focus();
    showStatus("OTP पाठवला आहे. मोबाईलवरील ६ अंकी OTP टाका.");
  });
});

document.querySelector("#student-verify-otp").addEventListener("click", () => {
  withBusy(async () => {
    if (!confirmationResult) {
      showStatus("आधी मोबाईलवर OTP मागवा.", true);
      return;
    }
    const credential = await confirmationResult.confirm(otpInput.value.trim());
    await createWebsiteSession(credential.user);
  });
});

document.querySelector("#student-register").addEventListener("click", () => {
  withBusy(async () => {
    const credential = await createUserWithEmailAndPassword(auth, emailInput.value.trim(), passwordInput.value);
    try {
      await sendEmailVerification(credential.user);
    } finally {
      await signOut(auth);
    }
    showStatus("खाते तयार झाले. लॉगिन करण्यापूर्वी ईमेलमधील पडताळणी दुवा उघडा.");
  });
});

document.querySelector("#student-google").addEventListener("click", () => {
  withBusy(async () => {
    const credential = await signInWithPopup(auth, new GoogleAuthProvider());
    await createWebsiteSession(credential.user);
  });
});
