import React from 'react';
import { createRoot } from 'react-dom/client';
import App from './App';
import './styles.css';
import './product-modules.css';
import 'molstar/build/viewer/molstar.css';
import './experience-polish.css';
import './structure-viewer.css';

const root = createRoot(document.getElementById('root')!);
root.render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);

if (import.meta.env.DEV && new URLSearchParams(window.location.search).has('e2e')) {
  Object.assign(window, { __riboregUnmountForE2E: () => root.unmount(), __riboregDisposeCount: 0 });
}
