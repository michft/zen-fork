const fs = require("fs");
const path = require("path");
const webpack = require("webpack");
const Overrides = require("./firefox-ios/Client/Assets/CC_Script/Overrides.ios.js");

// Matches glob 8's `<directory>/*.{js,mjs}` results and en-locale ordering.
const userScripts = (directory) =>
  fs
    .readdirSync(directory, { withFileTypes: true })
    .filter((entry) => entry.isFile() && !entry.name.startsWith(".") && /\.m?js$/.test(entry.name))
    .map((entry) => `${directory}/${entry.name}`)
    .sort((a, b) => a.localeCompare(b, "en"));

const AllFramesAtDocumentStart = userScripts("./firefox-ios/Client/Frontend/UserContent/UserScripts/AllFrames/AtDocumentStart");
const AllFramesAtDocumentEnd = userScripts("./firefox-ios/Client/Frontend/UserContent/UserScripts/AllFrames/AtDocumentEnd");
const MainFrameAtDocumentStart = userScripts("./firefox-ios/Client/Frontend/UserContent/UserScripts/MainFrame/AtDocumentStart");
const MainFrameAtDocumentEnd = userScripts("./firefox-ios/Client/Frontend/UserContent/UserScripts/MainFrame/AtDocumentEnd");
const WebcompatAllFramesAtDocumentStart = userScripts("./firefox-ios/Client/Frontend/UserContent/UserScripts/AllFrames/WebcompatAtDocumentStart");
const ProxyLeakGuardAllFramesAtDocumentStart = userScripts("./firefox-ios/Client/Frontend/UserContent/UserScripts/AllFrames/ProxyLeakGuardAtDocumentStart");
const AutofillAllFramesAtDocumentStart = userScripts("./firefox-ios/Client/Frontend/UserContent/UserScripts/AllFrames/AutofillAtDocumentStart");
const NightModeAllFramesAtDocumentStart = userScripts("./firefox-ios/Client/Frontend/UserContent/UserScripts/AllFrames/NightModeAtDocumentStart");
const AddressFormManager = userScripts("./firefox-ios/Client/Frontend/UserContent/UserScripts/AddressFormManager");
const TranslationsEngine = userScripts("./firefox-ios/Client/Frontend/UserContent/UserScripts/TranslationsEngine");
const TranslationsEngineWorker = [
  "./firefox-ios/Client/Assets/CC_Script/translations-engine.worker.js",
];

// Ensure the first script loaded at document start is __firefox__.js
// since it defines the `window.__firefox__` global.
const needsFirefoxFile = {
  AllFramesAtDocumentStart,

  // PDF content does not execute user scripts designated to
  // run at document start for some reason. So, we also need
  // to include __firefox__.js for the document end scripts.
  // ¯\_(ツ)_/¯
  AllFramesAtDocumentEnd,
  NightModeAllFramesAtDocumentStart,
};

for (let [name, files] of Object.entries(needsFirefoxFile)) {
  if (path.basename(files[0]) !== "__firefox__.js") {
    throw `ERROR: __firefox__.js is expected to be the first script in ${name}.js`;
  }
}

// Custom plugin used to replace imports used in Desktop code that use uris:
// resource://... and moz-src://... with Assets/...
// This is needed because aliases are not supported for URI imports.
// See: https://github.com/webpack/webpack/issues/12792
const CustomResourceURIWebpackPlugin =
  new webpack.NormalModuleReplacementPlugin(/^(?:resource|moz-src):(.*)/, function (
    resource
  ) {
    const issuer = path.basename(resource.contextInfo.issuer);
    const moduleName = path.basename(resource.request);
    const override = Overrides.ModuleOverrides[moduleName];
    if (override && issuer !== override) {
      resource.request = resource.request.replace(moduleName, override);
    }
    resource.request = resource.request.replace(/.*\//, "Assets/CC_Script/");
  });

module.exports = {
  mode: "production",
  cache: process.env.BILBY_INCREMENTAL_JS === "1" ? {
    type: "filesystem",
    cacheDirectory: path.resolve(__dirname, ".build/webpack"),
    buildDependencies: { config: [__filename, path.resolve(__dirname, "pnpm-lock.yaml")] },
  } : false,
  entry: {
    AllFramesAtDocumentStart,
    AllFramesAtDocumentEnd,
    MainFrameAtDocumentStart,
    MainFrameAtDocumentEnd,
    WebcompatAllFramesAtDocumentStart,
    ProxyLeakGuardAllFramesAtDocumentStart,
    NightModeAllFramesAtDocumentStart,
    AutofillAllFramesAtDocumentStart,
    AddressFormManager,
    TranslationsEngine,
    /// Use a custom name for the worker since it's fetched at runtime.
    /// We can't override it via our CustomResourceURIWebpackPlugin.
    /// This will generate `firefox-ios/Client/Assets/translations-engine.worker.js`
    "translations-engine.worker":  TranslationsEngineWorker,
  },
  output: {
    filename: "[name].js",
    path: path.resolve(__dirname, "firefox-ios/Client/Assets"),
  },
  module: {
    rules: [
      {
        test: /\.mjs$/,
        include: [path.resolve(__dirname, "firefox-ios/Client/Assets/CC_Script/")],
        type: "javascript/auto",
      },
    ],
  },
  plugins: [CustomResourceURIWebpackPlugin],
  resolve: {
    fallback: {
      url: require.resolve("page-metadata-parser"),
    },
    alias: {
      Assets: path.resolve(__dirname, "firefox-ios/Client/Assets"),
    },
  },
  performance: {
    hints: false,
  },
};
