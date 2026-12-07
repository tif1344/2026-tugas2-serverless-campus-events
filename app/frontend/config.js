// Edit this file per level. It is the ONLY file of the frontend you change.
// (Public values only: nothing here is secret. Never put an access key in this file.)
window.CE_CONFIG = {
  // Your group name, e.g. "kelompok-a". Shown in the page header.
  GROUP_NAME: "kelompok-x",

  // Level 1: the default "execute-api" URL of your HTTP API, e.g.
  //   "https://abc123.execute-api.ap-southeast-3.amazonaws.com"
  // Level 2 onwards: your custom domain, e.g. "https://api.contoh.my.id"
  // No trailing slash. Must be https (the page itself is served over https at Level 4).
  API_BASE: "https://REPLACE-ME.execute-api.ap-southeast-3.amazonaws.com",

  // Level 2: Cognito (leave empty before Level 2; the login box then stays hidden).
  COGNITO_REGION: "ap-southeast-3",
  COGNITO_CLIENT_ID: "",
};
