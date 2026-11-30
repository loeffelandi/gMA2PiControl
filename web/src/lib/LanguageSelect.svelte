<script lang="ts">
  import { language, setLanguage, t } from './locale.svelte';

  let selected = $derived(language());

  function choose(event: Event): void {
    const value = (event.currentTarget as HTMLSelectElement).value;
    setLanguage(value === 'en' ? 'en' : 'de');
  }
</script>

<label class="language-select">
  <span class="visually-hidden">{t('Sprache')}</span>
  <select aria-label={t('Sprache')} value={selected} onchange={choose}>
    <option value="de">Deutsch</option>
    <option value="en">English</option>
  </select>
</label>

<style>
  .language-select {
    display: inline-flex;
    align-items: center;
  }

  select {
    font: inherit;
    color: inherit;
    background: var(--surface-raised);
    border: 1px solid var(--border-strong);
    border-radius: var(--radius);
    padding: 0.35rem 0.55rem;
  }

  .visually-hidden {
    position: absolute;
    width: 1px;
    height: 1px;
    padding: 0;
    margin: -1px;
    overflow: hidden;
    clip: rect(0, 0, 0, 0);
    white-space: nowrap;
    border: 0;
  }
</style>
