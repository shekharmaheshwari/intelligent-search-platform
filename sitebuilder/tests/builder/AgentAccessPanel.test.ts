// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import { describe, it, expect, vi, afterEach } from 'vitest';
import { render, fireEvent, screen } from '@testing-library/svelte';
import AgentAccessPanel from '../../src/components/builder/AgentAccessPanel.svelte';
import { stubFetch } from '../helpers';

afterEach(() => vi.unstubAllGlobals());

const state = (over: Record<string, unknown> = {}) => ({
  page_id: 'pg1', enabled: false, supported: true, reason: '',
  mcp_url: 'http://localhost:8001/mcp/pages/pg1',
  discovery_url: 'http://localhost:8001/agents/pages/pg1',
  page_url: 'http://localhost:4321/p/pg1',
  tools: ['search', 'get_document'], rate_limit_per_minute: 60, ...over,
});

describe('AI agents panel', () => {
  it('turns agent access on and shows the MCP endpoint and setup command', async () => {
    let enabled = false;
    const { calls } = stubFetch({
      '/v1/pages/pg1/agents': (_u, body) => {
        if (body) enabled = body.enabled;
        return state({ enabled });
      },
    });
    render(AgentAccessPanel, { pageId: 'pg1' });
    const toggle = await screen.findByRole('checkbox');
    expect(screen.queryByText('http://localhost:8001/mcp/pages/pg1')).toBeNull();

    await fireEvent.click(toggle);
    await screen.findByText('http://localhost:8001/mcp/pages/pg1');
    expect(screen.getByText('claude mcp add --transport http store http://localhost:8001/mcp/pages/pg1')).toBeTruthy();
    expect(calls.find(c => c.method === 'PUT')?.body).toEqual({ enabled: true });
  });

  it('explains when the page is a pipeline page', async () => {
    stubFetch({ '/v1/pages/pg1/agents': () => state({ supported: false, reason: 'Pipeline pages are not supported yet.' }) });
    render(AgentAccessPanel, { pageId: 'pg1' });
    await screen.findByText('Pipeline pages are not supported yet.');
    expect(screen.queryByRole('checkbox')).toBeNull();
  });

  it('asks to publish first when the page is not saved', () => {
    render(AgentAccessPanel, { pageId: '' });
    expect(screen.getByText('Publish the page first, then turn on AI agents.')).toBeTruthy();
  });
});
