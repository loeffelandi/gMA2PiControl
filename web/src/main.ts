import { mount } from 'svelte';
import App from './App.svelte';
import './app.css';
import { guardNumberInputs } from './lib/numberInput';

guardNumberInputs();

const app = mount(App, { target: document.getElementById('app')! });

export default app;
