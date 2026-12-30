// Copyright 2026 Shekhar Maheshwari
// SPDX-License-Identifier: Apache-2.0

import type { FieldEntry, FieldConfig, DocumentItem, DocumentOrigin, ManualFormField, ManualDocFields, ImageSearchState, ImageSearchResult } from '../types';
import type {
  IndexMeta, IngestStatus, SearchResult,
  RestConnectorConfig, SitemapConnectorConfig, GSheetConnectorConfig, ShopifyConnectorConfig, S3ConnectorConfig,
  MappingConfig,
} from '../types';
import { api } from '../api';

/**
 * Repository for all index-related HTTP calls.
 *
 * Each method delegates directly to the ``api`` client and returns the raw DTO
 * unchanged.  No mapping, no business logic, no store access.
 */
export class IndexRepository {
  /** Fetch the full list of ISP indexes. */
  listIndexes(): Promise<IndexMeta[]> {
    return api.listIndexes();
  }

  /** Trigger auto-discovery of external Typesense collections not yet tracked by ISP. */
  discoverIndexes(): Promise<IndexMeta[]> {
    return api.discoverIndexes();
  }

  /**
   * Create a new ISP index.
   *
   * @param name         Display name for the index.
   * @param description  Optional human-readable description.
   * @param opts         Extra fields for catalog write-back / external sources.
   */
  createIndex(
    name: string,
    description: string,
    opts?: {
      is_external?: boolean;
      external_collection?: string;
      external_filter?: string;
      external_query_by?: string;
      external_title_field?: string;
      external_url_field?: string;
    }
  ): Promise<IndexMeta> {
    return api.createIndex(name, description, opts);
  }

  /** Fetch a single index by id. */
  getIndex(id: string): Promise<IndexMeta> {
    return api.getIndex(id);
  }

  /**
   * Delete an index and all its Typesense documents.
   * Returns the raw ``Response`` because the backend returns 204 No Content.
   */
  deleteIndex(id: string): Promise<Response> {
    return api.deleteIndex(id);
  }

  discardIndex(id: string): Promise<void> {
    return api.discardIndex(id);
  }

  /** Poll the current ingest/rebuild job state for an index. */
  getStatus(id: string): Promise<IngestStatus> {
    return api.getStatus(id);
  }

  /**
   * Start a REST ingest job that appends documents to the index.
   * Returns immediately with ``state=queued``; callers must poll ``getStatus``.
   */
  ingestRest(id: string, cfg: RestConnectorConfig): Promise<IngestStatus> {
    return api.ingestRest(id, cfg);
  }

  /**
   * Start a sitemap crawl job that appends pages to the index.
   * Returns immediately with ``state=queued``; callers must poll ``getStatus``.
   */
  ingestSitemap(id: string, cfg: SitemapConnectorConfig): Promise<IngestStatus> {
    return api.ingestSitemap(id, cfg);
  }

  /**
   * Start a Google Sheets ingest job that reads rows from the specified spreadsheet.
   * Returns immediately with ``state=queued``; callers must poll ``getStatus``.
   */
  ingestGSheet(id: string, cfg: GSheetConnectorConfig): Promise<IngestStatus> {
    return api.ingestGSheet(id, cfg);
  }

  ingestShopify(id: string, cfg: ShopifyConnectorConfig): Promise<IngestStatus> {
    return api.ingestShopify(id, cfg);
  }

  saveShopifyConnector(id: string, cfg: ShopifyConnectorConfig): Promise<IndexMeta> {
    return api.saveShopifyConnector(id, cfg);
  }

  /**
   * Start an AWS S3 ingest job that reads every supported object under the bucket/prefix.
   * Returns immediately with ``state=queued``; callers must poll ``getStatus``.
   */
  ingestS3(id: string, cfg: S3ConnectorConfig): Promise<IngestStatus> {
    return api.ingestS3(id, cfg);
  }

  /** Paginated listing of all documents in an index, sorted newest first. */
  listDocuments(id: string, page?: number, perPage?: number, origin?: DocumentOrigin): Promise<SearchResult> {
    return api.listDocuments(id, page, perPage, origin);
  }

  /** Fields the manual document form should render. */
  getManualFormSchema(id: string): Promise<{ fields: ManualFormField[] }> {
    return api.getManualFormSchema(id);
  }

  /** Stored form values of a manual document. */
  getManualDocument(id: string, docId: string): Promise<{ id: string; fields: ManualDocFields }> {
    return api.getManualDocument(id, docId);
  }

  /** Add a manual document. */
  createManualDocument(id: string, fields: ManualDocFields): Promise<DocumentItem> {
    return api.createManualDocument(id, fields);
  }

  /** Replace a manual document. */
  updateManualDocument(id: string, docId: string, fields: ManualDocFields): Promise<DocumentItem> {
    return api.updateManualDocument(id, docId, fields);
  }

  /** Delete a manual document. */
  deleteManualDocument(id: string, docId: string): Promise<void> {
    return api.deleteManualDocument(id, docId);
  }

  /**
   * Partially update a document's editorial signals.
   *
   * @param popularity      Search boost score (0 = neutral, higher = boosted).
   * @param isFeatured      Whether to pin this document as a featured result.
   * @param boostEqual      Queries that must exactly match to boost this document.
   * @param boostContains   Query substrings that trigger a softer boost.
   */
  updateDocument(
    indexId: string,
    docId: string,
    popularity: number,
    isFeatured: boolean,
    boostEqual: string[],
    boostContains: string[],
  ): Promise<{ ok: boolean }> {
    return api.updateDocument(indexId, docId, popularity, isFeatured, boostEqual, boostContains);
  }

  /**
   * Search documents in an index.
   *
   * @param mode  ``hybrid`` (default) | ``lexical`` | ``semantic``
   */
  search(id: string, q: string, mode: string, page?: number, perPage?: number): Promise<SearchResult> {
    return api.search(id, q, mode, page, perPage);
  }

  /**
   * Full rebuild: drop all existing documents and re-fetch from the connector.
   * Callers must poll ``getStatus`` to track progress.
   */
  rebuild(id: string, cfg: RestConnectorConfig | SitemapConnectorConfig | GSheetConnectorConfig | ShopifyConnectorConfig | S3ConnectorConfig): Promise<IngestStatus> {
    return api.rebuild(id, cfg);
  }

  /** Persist sitemap connector config without triggering a crawl. */
  saveRestConnector(id: string, cfg: RestConnectorConfig): Promise<IndexMeta> {
    return api.saveRestConnector(id, cfg);
  }

  saveSitemapConnector(id: string, cfg: SitemapConnectorConfig): Promise<IndexMeta> {
    return api.saveSitemapConnector(id, cfg);
  }

  saveGsheetConnector(id: string, cfg: GSheetConnectorConfig): Promise<IndexMeta> {
    return api.saveGsheetConnector(id, cfg);
  }

  /** Persist AWS S3 connector config without triggering an ingest. */
  saveS3Connector(id: string, cfg: S3ConnectorConfig): Promise<IndexMeta> {
    return api.saveS3Connector(id, cfg);
  }

  /**
   * Set (or clear) the per-index embedding model override.
   *
   * @param modelId  Model id string (e.g. ``"voyage-3"``).
   *                 Pass ``""`` to revert to the global default.
   */
  setIndexEmbedModel(id: string, modelId: string): Promise<IndexMeta> {
    return api.setIndexEmbedModel(id, modelId);
  }

  /** Enable or disable the version recency boost for an index. */
  setVersionBoost(id: string, enabled: boolean): Promise<IndexMeta> {
    return api.setVersionBoost(id, enabled);
  }

  /**
   * Set or clear the intent label for an index.
   *
   * @param intentLabel  Free-text label (e.g. ``"device"``, ``"accessory"``).
   *                     Pass ``""`` to clear the label.
   */
  saveIntentLabel(indexId: string, intentLabel: string): Promise<IndexMeta> {
    return api.saveIntentLabel(indexId, intentLabel);
  }

  /**
   * Save field renames and value overrides onto the existing connector config.
   *
   * Both maps must be supplied together — the caller is responsible for including
   * whichever map it is not editing so the other is not silently cleared.
   */
  saveMapping(indexId: string, cfg: MappingConfig): Promise<IndexMeta> {
    return api.saveMapping(indexId, cfg);
  }

  getFields(indexId: string): Promise<{ fields: FieldEntry[] }> {
    return api.getFields(indexId);
  }

  updateField(indexId: string, fieldName: string, patch: Partial<FieldConfig>): Promise<FieldEntry> {
    return api.updateField(indexId, fieldName, patch);
  }

  /** Image search config and status. */
  getImageSearch(indexId: string): Promise<ImageSearchState> {
    return api.getImageSearch(indexId);
  }

  /** Enable/disable image search for an index. */
  saveImageSearch(indexId: string, enabled: boolean, field: string): Promise<ImageSearchState> {
    return api.saveImageSearch(indexId, enabled, field);
  }

  /** Re-embed product images. */
  reindexImages(indexId: string): Promise<{ state: string }> {
    return api.reindexImages(indexId);
  }

  /** Search by image and/or text. */
  searchByImage(indexId: string, image: string, q?: string, perPage?: number): Promise<ImageSearchResult> {
    return api.searchByImage(indexId, image, q, perPage);
  }
}

export const indexRepository = new IndexRepository();
