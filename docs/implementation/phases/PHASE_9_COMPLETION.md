# Phase 9 — MCP Agent Layer (Complete)

**Status:** Complete  
**Port:** 8011

## Delivered

- `services/pharmacy-mcp/` using `mcp` package
- Read-only tools: get_prescription, get_pipeline_status, get_validation_result, get_review_queue, summarize_prescription
- Calls coordinator/intake/validation via httpx

## Success criteria

- [x] MCP tools query pipeline end-to-end
- [x] Summarize prescription (read-only text)
- [x] Core pipeline unchanged — MCP is facade only
