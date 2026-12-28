// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect } from 'vitest';
import { render, fireEvent, screen } from '@testing-library/svelte';
import { tick } from 'svelte';
import CurlPasteField from '../../../src/components/sources/CurlPasteField.svelte';
import RestConnectorTab from '../../../src/components/sources/RestConnectorTab.svelte';

const CURL = `curl -X POST 'https://api.example.com/items' -H 'X-Key: abc' -d '{"q": 1}'`;

describe('CurlPasteField', () => {
  it('clears the box after a curl command is parsed', async () => {
    render(CurlPasteField);
    const box = screen.getByLabelText('Paste a curl command') as HTMLTextAreaElement;
    await fireEvent.input(box, { target: { value: CURL } });
    expect(box.value).toBe('');
    expect(screen.queryByText(/Could not find URL|Must start/)).toBeNull();
  });

  it('shows an error for text that is not curl', async () => {
    render(CurlPasteField);
    await fireEvent.input(screen.getByLabelText('Paste a curl command'), { target: { value: 'wget x' } });
    expect(screen.getByText('Must start with "curl"')).toBeTruthy();
  });

  it('fills the Connector tab request fields', async () => {
    render(RestConnectorTab, { indexId: 'i1', connector: { type: 'rest', url: 'https://old.test', method: 'GET' } });
    await fireEvent.input(screen.getByLabelText('Paste a curl command'), { target: { value: CURL } });
    await tick();
    expect((screen.getByPlaceholderText('https://api.example.com/data') as HTMLInputElement).value)
      .toBe('https://api.example.com/items');
    expect((screen.getByDisplayValue('POST') as HTMLSelectElement).value).toBe('POST');
    expect(screen.getByDisplayValue('{"q": 1}')).toBeTruthy();
  });
});
