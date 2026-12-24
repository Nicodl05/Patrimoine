import '@fontsource-variable/figtree/wght.css';
import '@fontsource/bricolage-grotesque/600.css';
import { mount } from 'svelte';
import App from './App.svelte';
import './app.css';

const target = document.getElementById('app');
if (target) mount(App, { target });
