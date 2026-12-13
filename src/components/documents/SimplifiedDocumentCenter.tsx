import React, { useMemo, useRef, useState } from 'react';
import {
  AlertTriangle,
  CheckCircle2,
  Download,
  Edit3,
  Eye,
  FileText,
  MessageSquare,
  Sparkles,
  Trash2,
  UploadCloud,
  X,
} from 'lucide-react';
import { useApp } from '../../context/AppContext';
import {
  EcosystemDocumentRecord,
  EcosystemDocumentType,
  ProviderCategory,
  Shipment,
  SimplifiedDocumentCategory,
} from '../../types';
import {
  analyzeEcosystemDocumentApi,
  deleteEcosystemDocumentApi,
  fetchDocumentDownloadBlobApi,
  fetchDocumentPresignedUrlApi,
  postCommunicationApi,
  reviewEcosystemDocumentApi,
  updateEcosystemDocumentApi,
  uploadEcosystemDocumentBinaryApi,
} from '../../services/ecosystemApi';
import {
  DOCUMENT_TYPE_LABELS,
  getSimplifiedCategory,
  ROLE_UPLOAD_OPTIONS,
  SIMPLIFIED_DOCUMENT_CATEGORIES,
} from '../../utils/documentCategories';
import { EmptyState } from '../common/EmptyState';

interface UploadQueueItem {
  id: string;
  fileName: string;
  sizeLabel: string;
  progress: number;
  status: 'uploading' | 'done' | 'error';
  error?: string;
}

interface SimplifiedDocumentCenterProps {
  shipments: Shipment[];
  documents: EcosystemDocumentRecord[];
  fixedShipmentId?: string;
  onRefresh: () => Promise<void>;
}

const ACCEPTED_EXTENSIONS = new Set(['pdf', 'docx', 'jpg', 'jpeg', 'png']);

const SHAREABLE_PARTNERS: { key: ProviderCategory; label: string }[] = [
  { key: 'freight_forwarder', label: 'Freight Forwarder' },
  { key: 'customs_broker', label: 'Customs Broker' },
  { key: 'transporter', label: 'Transporter' },
  { key: 'warehouse', label: 'Warehouse' },
  { key: 'shipping_line', label: 'Shipping Line' },
];

export const SimplifiedDocumentCenter: React.FC<SimplifiedDocumentCenterProps> = ({
  shipments,
  documents,
  fixedShipmentId,
  onRefresh,
}) => {
  const { user, addToast } = useApp();
  const fileInputRef = useRef<HTMLInputElement>(null);

  const roleOptions = useMemo(
    () => ROLE_UPLOAD_OPTIONS[user.role] ?? ROLE_UPLOAD_OPTIONS.exporter,
    [user.role]
  );

  const [selectedShipmentId, setSelectedShipmentId] = useState<string>(
    fixedShipmentId || shipments[0]?.reference || shipments[0]?.id || ''
  );
  const [selectedDocType, setSelectedDocType] = useState<EcosystemDocumentType | 'auto'>('auto');
  const [dragActive, setDragActive] = useState(false);
  const [uploadQueue, setUploadQueue] = useState<UploadQueueItem[]>([]);

  const [activeCategory, setActiveCategory] = useState<'All' | SimplifiedDocumentCategory>('All');
  const [search, setSearch] = useState('');
  const [shipmentFilter, setShipmentFilter] = useState<string>(fixedShipmentId || 'all');
  const [statusFilter, setStatusFilter] = useState<string>('all');

  const [editingDoc, setEditingDoc] = useState<EcosystemDocumentRecord | null>(null);
  const [editType, setEditType] = useState<EcosystemDocumentType>('commercial_invoice');
  const [editFieldsJson, setEditFieldsJson] = useState<string>('{}');
  const [editShared, setEditShared] = useState<ProviderCategory[]>([]);
  const [savingEdit, setSavingEdit] = useState(false);

  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [previewTitle, setPreviewTitle] = useState<string>('');
  const [previewMime, setPreviewMime] = useState<string>('');
  const [analyzingId, setAnalyzingId] = useState<string | null>(null);
  const [reviewingId, setReviewingId] = useState<string | null>(null);

  const targetShipmentId = fixedShipmentId || selectedShipmentId;

  const formatBytes = (bytes: number) => {
    const kb = Math.max(1, Math.round(bytes / 1024));
    return kb > 1024 ? `${(kb / 1024).toFixed(1)} MB` : `${kb} KB`;
  };

  const handleFilesSelected = async (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;
    if (!targetShipmentId) {
      addToast({
        title: 'Select a shipment first',
        description: 'Choose which shipment these documents belong to before uploading.',
        variant: 'error',
      });
      return;
    }

    const files = Array.from(fileList);
    for (const file of files) {
      const ext = file.name.split('.').pop()?.toLowerCase() || '';
      const queueId = `${file.name}-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`;
      if (!ACCEPTED_EXTENSIONS.has(ext)) {
        setUploadQueue((prev) => [
          {
            id: queueId,
            fileName: file.name,
            sizeLabel: formatBytes(file.size),
            progress: 100,
            status: 'error',
            error: 'Unsupported format. Allowed: PDF, DOCX, JPG, PNG.',
          },
          ...prev.slice(0, 7),
        ]);
        continue;
      }

      setUploadQueue((prev) => [
        {
          id: queueId,
          fileName: file.name,
          sizeLabel: formatBytes(file.size),
          progress: 35,
          status: 'uploading',
        },
        ...prev.slice(0, 7),
      ]);

      try {
        const uploaded = await uploadEcosystemDocumentBinaryApi(
          user.id,
          user.role,
          targetShipmentId,
          file,
          selectedDocType,
          ''
        );
        setUploadQueue((prev) =>
          prev.map((q) => (q.id === queueId ? { ...q, progress: 100, status: 'done' } : q))
        );
        addToast({
          title: 'Document uploaded & processed',
          description: `${file.name} classified as ${DOCUMENT_TYPE_LABELS[uploaded.document_type] ?? uploaded.document_type}.`,
          variant: 'success',
        });
      } catch (err) {
        const msg = err instanceof Error ? err.message : 'Upload failed.';
        setUploadQueue((prev) =>
          prev.map((q) =>
            q.id === queueId ? { ...q, progress: 100, status: 'error', error: msg } : q
          )
        );
        addToast({
          title: `Failed: ${file.name}`,
          description: msg,
          variant: 'error',
        });
      }
    }

    if (fileInputRef.current) fileInputRef.current.value = '';
    await onRefresh();
  };

  const filteredDocs = useMemo(() => {
    const q = search.trim().toLowerCase();
    return documents.filter((doc) => {
      if (fixedShipmentId && doc.shipment_id !== fixedShipmentId) return false;
      if (!fixedShipmentId && shipmentFilter !== 'all' && doc.shipment_id !== shipmentFilter) {
        return false;
      }
      const cat = doc.category || getSimplifiedCategory(doc.document_type);
      if (activeCategory !== 'All' && cat !== activeCategory) return false;
      if (statusFilter !== 'all' && doc.status !== statusFilter) return false;
      if (!q) return true;
      const label = DOCUMENT_TYPE_LABELS[doc.document_type] ?? doc.document_type;
      return (
        doc.file_name.toLowerCase().includes(q) ||
        label.toLowerCase().includes(q) ||
        doc.shipment_id.toLowerCase().includes(q) ||
        doc.uploaded_by_name.toLowerCase().includes(q)
      );
    });
  }, [documents, fixedShipmentId, shipmentFilter, activeCategory, statusFilter, search]);

  const groupedByShipment = useMemo(() => {
    const shipmentById = new Map<string, Shipment>();
    for (const s of shipments) {
      shipmentById.set(s.id, s);
      if (s.reference) shipmentById.set(s.reference, s);
    }
    const groups = new Map<
      string,
      { shipmentId: string; shipmentName: string; shipmentNumber: string; docs: EcosystemDocumentRecord[] }
    >();
    for (const doc of filteredDocs) {
      const s = shipmentById.get(doc.shipment_id);
      const key = s?.id || doc.shipment_id || 'unassigned';
      if (!groups.has(key)) {
        groups.set(key, {
          shipmentId: doc.shipment_id,
          shipmentName: s?.name || 'Shipment',
          shipmentNumber: s?.reference || doc.shipment_id || '—',
          docs: [],
        });
      }
      groups.get(key)!.docs.push(doc);
    }
    return Array.from(groups.values());
  }, [filteredDocs, shipments]);

  const handleDownload = async (doc: EcosystemDocumentRecord) => {
    try {
      const presigned = await fetchDocumentPresignedUrlApi(user.id, user.role, doc.document_id, false);
      if (presigned.storage_backend === 's3') {
        window.open(presigned.url, '_blank', 'noopener,noreferrer');
        return;
      }
      const { blob, filename } = await fetchDocumentDownloadBlobApi(
        user.id,
        user.role,
        doc.document_id,
        false
      );
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = filename || doc.file_name;
      a.click();
      URL.revokeObjectURL(url);
    } catch (err) {
      addToast({
        title: 'Download failed',
        description: err instanceof Error ? err.message : 'Unable to download file.',
        variant: 'error',
      });
    }
  };

  const handlePreview = async (doc: EcosystemDocumentRecord) => {
    try {
      const { blob } = await fetchDocumentDownloadBlobApi(user.id, user.role, doc.document_id, true);
      const url = URL.createObjectURL(blob);
      setPreviewUrl(url);
      setPreviewTitle(doc.file_name);
      setPreviewMime(doc.mime_type);
    } catch (err) {
      addToast({
        title: 'Preview unavailable',
        description: err instanceof Error ? err.message : 'Could not preview this file.',
        variant: 'error',
      });
    }
  };

  const handleDelete = async (doc: EcosystemDocumentRecord) => {
    try {
      await deleteEcosystemDocumentApi(user.id, user.role, doc.document_id);
      addToast({
        title: 'Document deleted',
        description: `${doc.file_name} was removed.`,
        variant: 'info',
      });
      await onRefresh();
    } catch (err) {
      addToast({
        title: 'Delete failed',
        description: err instanceof Error ? err.message : 'Permission denied.',
        variant: 'error',
      });
    }
  };

  const handleShareInChat = async (doc: EcosystemDocumentRecord) => {
    try {
      await postCommunicationApi(user.id, user.role, doc.shipment_id, {
        message_type: 'document_query',
        body: `Attached document: ${doc.file_name} (${DOCUMENT_TYPE_LABELS[doc.document_type] ?? doc.document_type} v${doc.version})`,
        document_id: doc.document_id,
      });
      addToast({
        title: 'Attached to shipment chat',
        description: `${doc.file_name} shared in ${doc.shipment_id} Socket.IO workspace chat.`,
        variant: 'success',
      });
      await onRefresh();
    } catch (err) {
      addToast({
        title: 'Chat share failed',
        description: err instanceof Error ? err.message : 'Unable to attach document to chat.',
        variant: 'error',
      });
    }
  };

  const handleAnalyze = async (doc: EcosystemDocumentRecord) => {
    setAnalyzingId(doc.document_id);
    try {
      const analyzed = await analyzeEcosystemDocumentApi(user.id, user.role, doc.document_id);
      const mismatches = (analyzed.field_comparison ?? []).filter((c) => c.status === 'mismatch').length;
      const detectedLabel =
        DOCUMENT_TYPE_LABELS[(analyzed.ai_detected_type as EcosystemDocumentType) || analyzed.document_type] ??
        analyzed.ai_detected_type ??
        analyzed.document_type;
      addToast({
        title: 'AI Document Analysis Complete',
        description: `${doc.file_name} → ${detectedLabel}${
          mismatches > 0 ? ` · ${mismatches} mismatch(es) flagged vs shipment` : ' · No mismatches detected'
        }.`,
        variant: mismatches > 0 ? 'info' : 'success',
      });
      await onRefresh();
    } catch (err) {
      addToast({
        title: 'Analysis failed',
        description: err instanceof Error ? err.message : 'Unable to analyze document.',
        variant: 'error',
      });
    } finally {
      setAnalyzingId(null);
    }
  };

  const handleReviewDecision = async (
    doc: EcosystemDocumentRecord,
    decision: 'APPROVED' | 'REJECTED'
  ) => {
    setReviewingId(doc.document_id);
    try {
      const note =
        decision === 'REJECTED'
          ? window.prompt('Enter rejection / correction note for exporter:', 'Please verify highlighted fields') ??
            'Correction requested.'
          : 'Verified and approved for shipment clearance.';
      await reviewEcosystemDocumentApi(user.id, user.role, doc.document_id, decision, note);
      addToast({
        title: `Document ${decision === 'APPROVED' ? 'Approved' : 'Rejected'}`,
        description: `${doc.file_name} marked as ${decision}.`,
        variant: decision === 'APPROVED' ? 'success' : 'info',
      });
      await onRefresh();
    } catch (err) {
      addToast({
        title: 'Review update failed',
        description: err instanceof Error ? err.message : 'Unable to update review status.',
        variant: 'error',
      });
    } finally {
      setReviewingId(null);
    }
  };

  const openEditModal = (doc: EcosystemDocumentRecord) => {
    setEditingDoc(doc);
    setEditType(doc.document_type);
    setEditFieldsJson(JSON.stringify(doc.extracted_fields ?? {}, null, 2));
    setEditShared(doc.allowed_categories ?? []);
  };

  const saveEdit = async () => {
    if (!editingDoc) return;
    setSavingEdit(true);
    try {
      let parsedFields: Record<string, unknown> | undefined;
      if (editFieldsJson.trim()) {
        parsedFields = JSON.parse(editFieldsJson) as Record<string, unknown>;
      }
      await updateEcosystemDocumentApi(user.id, user.role, editingDoc.document_id, {
        document_type: editType,
        extracted_fields: parsedFields,
        shared_categories: editShared,
      });
      addToast({
        title: 'Document updated',
        description: 'Classification, extracted fields, and sharing permissions saved.',
        variant: 'success',
      });
      setEditingDoc(null);
      await onRefresh();
    } catch (err) {
      addToast({
        title: 'Update failed',
        description: err instanceof Error ? err.message : 'Check JSON syntax or permissions.',
        variant: 'error',
      });
    } finally {
      setSavingEdit(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Single Clean Upload Area (hidden for Customs Broker review-only role) */}
      {user.role !== 'customs' && (
      <div className="border border-[#DDD8D0] bg-white p-5 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-[0.12em] text-[#77736D]">
              AI-Assisted Document Upload
            </p>
            <h2 className="font-serif text-lg font-semibold text-[#1A1A1A]">
              Drop shipment documents here
            </h2>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {!fixedShipmentId && (
              <select
                value={selectedShipmentId}
                onChange={(e) => setSelectedShipmentId(e.target.value)}
                aria-label="Target shipment"
                className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-1.5 text-xs text-[#1A1A1A]"
              >
                <option value="">Select shipment...</option>
                {shipments.map((s) => (
                  <option key={s.id} value={s.reference || s.id}>
                    {s.reference} — {s.name}
                  </option>
                ))}
              </select>
            )}

            <select
              value={selectedDocType}
              onChange={(e) => setSelectedDocType(e.target.value as EcosystemDocumentType | 'auto')}
              aria-label="Role document type"
              className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-1.5 text-xs text-[#1A1A1A]"
            >
              <option value="auto">AI Auto-Detect Document Type</option>
              {roleOptions.map((opt) => (
                <option key={opt.value} value={opt.value}>
                  {opt.label} ({opt.category})
                </option>
              ))}
            </select>
          </div>
        </div>

        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragActive(false);
            void handleFilesSelected(e.dataTransfer.files);
          }}
          onClick={() => fileInputRef.current?.click()}
          className={`cursor-pointer border border-dashed p-6 text-center transition-colors ${
            dragActive
              ? 'border-[#D94E28] bg-[#FDF0ED]/60'
              : 'border-[#CCC6BC] bg-[#FAF8F5] hover:border-[#1A1A1A]'
          }`}
        >
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept=".pdf,.docx,.jpg,.jpeg,.png"
            onChange={(e) => void handleFilesSelected(e.target.files)}
            className="hidden"
          />
          <UploadCloud className="mx-auto h-7 w-7 text-[#D94E28]" />
          <p className="mt-2 text-sm font-medium text-[#1A1A1A]">
            Drag and drop files, or click to select multiple files
          </p>
          <p className="mt-1 text-xs text-[#77736D]">
            Supports PDF, DOCX, JPG, PNG · Stored securely in S3 / PostgreSQL · AI extracts & compares fields automatically
          </p>
        </div>

        {uploadQueue.length > 0 && (
          <div className="space-y-1.5">
            {uploadQueue.map((item) => (
              <div
                key={item.id}
                className="flex items-center justify-between border border-[#EAE6DF] bg-[#FAF8F5] px-3 py-2 text-xs"
              >
                <div className="min-w-0 flex-1 pr-3">
                  <p className="truncate font-medium text-[#1A1A1A]">
                    {item.fileName} <span className="text-[#77736D]">({item.sizeLabel})</span>
                  </p>
                  {item.error && <p className="text-[11px] text-[#B42318]">{item.error}</p>}
                </div>
                <span
                  className={`text-[11px] font-medium ${
                    item.status === 'done'
                      ? 'text-[#28734D]'
                      : item.status === 'error'
                        ? 'text-[#B42318]'
                        : 'text-[#D94E28]'
                  }`}
                >
                  {item.status === 'uploading'
                    ? `Uploading ${item.progress}%`
                    : item.status === 'done'
                      ? 'Uploaded'
                      : 'Failed'}
                </span>
              </div>
            ))}
          </div>
        )}
      </div>
      )}

      {/* Six Simplified Category Tabs + Search/Filters */}
      <div className="space-y-3">
        <div className="flex flex-wrap gap-1.5">
          {(['All', ...SIMPLIFIED_DOCUMENT_CATEGORIES] as const).map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setActiveCategory(cat)}
              className={`rounded-sm border px-3 py-1.5 text-xs font-medium transition-colors ${
                activeCategory === cat
                  ? 'border-[#1A1A1A] bg-[#1A1A1A] text-white'
                  : 'border-[#DDD8D0] bg-white text-[#4F4B45] hover:bg-[#FAF8F5]'
              }`}
            >
              {cat}
            </button>
          ))}
        </div>

        <div className="flex flex-col gap-2.5 border border-[#DDD8D0] bg-white p-3.5 sm:flex-row sm:items-center sm:justify-between">
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search file name, document type, or uploader..."
            className="w-full sm:max-w-xs rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-1.5 text-xs focus:border-[#1A1A1A] focus:outline-none"
          />
          <div className="flex flex-wrap items-center gap-2">
            {!fixedShipmentId && (
              <select
                value={shipmentFilter}
                onChange={(e) => setShipmentFilter(e.target.value)}
                className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-2.5 py-1.5 text-xs"
              >
                <option value="all">All Shipments</option>
                {shipments.map((s) => (
                  <option key={s.id} value={s.reference || s.id}>
                    {s.reference}
                  </option>
                ))}
              </select>
            )}
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-2.5 py-1.5 text-xs"
            >
              <option value="all">All Statuses</option>
              <option value="UPLOADED">Uploaded</option>
              <option value="UNDER_REVIEW">Under Review</option>
              <option value="APPROVED">Approved</option>
              <option value="REJECTED">Rejected</option>
              <option value="SUPERSEDED">Superseded</option>
            </select>
          </div>
        </div>
      </div>

      {/* Document List */}
      {filteredDocs.length === 0 ? (
        <EmptyState
          title={documents.length === 0 ? 'No documents uploaded yet.' : 'No matching documents'}
          description={
            documents.length === 0
              ? 'Drag and drop files above to upload and classify shipment documents.'
              : 'Adjust your category, shipment, or search filter.'
          }
        />
      ) : user.role === 'customs' && !fixedShipmentId ? (
        <div className="space-y-6">
          {groupedByShipment.map((group) => (
            <div key={group.shipmentId} className="space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#DDD8D0] pb-2">
                <div>
                  <h3 className="font-serif text-base font-semibold text-[#1A1A1A]">
                    {group.shipmentName}
                  </h3>
                  <p className="text-xs font-mono text-[#77736D]">
                    Shipment No: {group.shipmentNumber}
                  </p>
                </div>
                <span className="rounded-sm bg-[#F0EDE7] px-2.5 py-1 text-xs font-medium text-[#57534E]">
                  {group.docs.length} {group.docs.length === 1 ? 'document' : 'documents'}
                </span>
              </div>
              <div className="space-y-3">
                {group.docs.map((doc) => {
                  const cat = doc.category || getSimplifiedCategory(doc.document_type);
                  const label = DOCUMENT_TYPE_LABELS[doc.document_type] ?? doc.document_type;
                  const canDelete =
                    doc.uploaded_by_user_id === user.id || user.role === 'exporter' || user.role === 'admin';
                  const mismatches = (doc.field_comparison ?? []).filter((c) => c.status === 'mismatch');

                  return (
                    <div
                      key={doc.document_id}
                      className="border border-[#DDD8D0] bg-white p-4 space-y-3"
                    >
                      <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
                        <div className="space-y-1">
                          <div className="flex flex-wrap items-center gap-2">
                            <FileText className="h-4 w-4 text-[#D94E28]" />
                            <span className="font-medium text-sm text-[#1A1A1A]">{doc.file_name}</span>
                            <span className="rounded-sm bg-[#F0EDE7] px-1.5 py-0.5 text-[10px] font-medium">
                              v{doc.version}
                            </span>
                            <span className="rounded-sm border border-[#DDD8D0] px-2 py-0.5 text-[10px] font-medium text-[#57534E]">
                              {cat}
                            </span>
                            <span className="rounded-sm bg-[#EBF5FF] px-2 py-0.5 text-[10px] font-medium text-[#1D4ED8]">
                              {label}
                            </span>
                            <span className="rounded-sm bg-[#F5F5F4] px-2 py-0.5 text-[10px] font-medium text-[#57534E]">
                              {doc.status}
                            </span>
                          </div>
                          <p className="text-xs text-[#77736D]">
                            Uploaded by {doc.uploaded_by_name} ({doc.uploaded_by_role.replace(/_/g, ' ')})
                          </p>
                        </div>

                        <div className="flex flex-wrap items-center gap-1.5">
                          <button
                            type="button"
                            onClick={() => handlePreview(doc)}
                            className="inline-flex items-center gap-1 rounded-sm border border-[#DDD8D0] px-2.5 py-1 text-xs hover:bg-[#FAF8F5]"
                          >
                            <Eye className="h-3.5 w-3.5" />
                            Preview
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDownload(doc)}
                            className="inline-flex items-center gap-1 rounded-sm border border-[#DDD8D0] px-2.5 py-1 text-xs hover:bg-[#FAF8F5]"
                          >
                            <Download className="h-3.5 w-3.5" />
                            Download
                          </button>
                          <button
                            type="button"
                            onClick={() => openEditModal(doc)}
                            className="inline-flex items-center gap-1 rounded-sm border border-[#DDD8D0] px-2.5 py-1 text-xs hover:bg-[#FAF8F5]"
                          >
                            <Edit3 className="h-3.5 w-3.5" />
                            Correct
                          </button>
                          {canDelete && (
                            <button
                              type="button"
                              onClick={() => handleDelete(doc)}
                              className="inline-flex items-center gap-1 rounded-sm border border-[#EBBAB0] px-2.5 py-1 text-xs text-[#B42318] hover:bg-[#FDF0ED]"
                            >
                              <Trash2 className="h-3.5 w-3.5" />
                              Delete
                            </button>
                          )}
                        </div>
                      </div>

                      {doc.ai_processing_status && (
                        <div className="border-t border-[#F0EDE7] pt-2.5 space-y-2">
                          <div className="flex flex-wrap items-center justify-between gap-2 text-xs">
                            {mismatches.length > 0 ? (
                              <span className="inline-flex items-center gap-1 text-[#B42318] font-medium">
                                <AlertTriangle className="h-3.5 w-3.5" />
                                {mismatches.length} mismatch(es) vs shipment record
                              </span>
                            ) : (
                              <span className="inline-flex items-center gap-1 text-[#28734D]">
                                <CheckCircle2 className="h-3.5 w-3.5" />
                                No shipment mismatches detected
                              </span>
                            )}
                            <span className="text-[11px] text-[#77736D]">
                              {doc.ai_disclaimer ||
                                'AI extraction assists review only and does not constitute legal verification.'}
                            </span>
                          </div>

                          {doc.field_comparison && doc.field_comparison.length > 0 && (
                            <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-3">
                              {doc.field_comparison.map((c) => (
                                <div
                                  key={c.field}
                                  className={`rounded-sm border px-2.5 py-1.5 text-[11px] ${
                                    c.status === 'mismatch'
                                      ? 'border-[#EBBAB0] bg-[#FDF0ED] text-[#B42318]'
                                      : c.status === 'match'
                                        ? 'border-[#B8DEC9] bg-[#EEF7F2] text-[#28734D]'
                                        : 'border-[#DDD8D0] bg-[#FAF8F5] text-[#57534E]'
                                  }`}
                                >
                                  <span className="font-semibold uppercase">{c.field}:</span>{' '}
                                  {c.extracted_value ? c.extracted_value : 'Missing in document'}
                                  {c.status === 'mismatch' && c.shipment_value
                                    ? ` (Shipment: ${c.shipment_value})`
                                    : ''}
                                </div>
                              ))}
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          ))}
        </div>
      ) : (
        <div className="space-y-3">
          {filteredDocs.map((doc) => {
            const cat = doc.category || getSimplifiedCategory(doc.document_type);
            const label = DOCUMENT_TYPE_LABELS[doc.document_type] ?? doc.document_type;
            const canDelete =
              doc.uploaded_by_user_id === user.id || user.role === 'exporter' || user.role === 'admin';
            const mismatches = (doc.field_comparison ?? []).filter((c) => c.status === 'mismatch');

            return (
              <div
                key={doc.document_id}
                className="border border-[#DDD8D0] bg-white p-4 space-y-3"
              >
                <div className="flex flex-col gap-3 md:flex-row md:items-start md:justify-between">
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <FileText className="h-4 w-4 text-[#D94E28]" />
                      <span className="font-medium text-sm text-[#1A1A1A]">{doc.file_name}</span>
                      <span className="rounded-sm bg-[#F0EDE7] px-1.5 py-0.5 text-[10px] font-medium">
                        v{doc.version}
                      </span>
                      <span className="rounded-sm bg-[#F9EAE3] px-2 py-0.5 text-[10px] font-semibold text-[#A53518]">
                        {cat}
                      </span>
                      <span className="rounded-sm bg-[#EDF3FC] px-2 py-0.5 text-[10px] font-medium text-[#1D4ED8]">
                        {doc.status}
                      </span>
                      {doc.ai_detected_type && (
                        <span className="inline-flex items-center gap-1 rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-2 py-0.5 text-[10px] text-[#4F4B45]">
                          <Sparkles className="h-3 w-3 text-[#D94E28]" />
                          AI: {label}
                          {doc.ai_confidence ? ` (${Math.round(doc.ai_confidence * 100)}%)` : ''}
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-[#4F4B45]">
                      Shipment <span className="font-mono font-medium">{doc.shipment_id}</span> ·
                      Uploaded by {doc.uploaded_by_name} ({doc.uploaded_by_role}) on{' '}
                      {new Date(doc.uploaded_at).toLocaleDateString()} · {formatBytes(doc.file_size_bytes)}
                    </p>
                  </div>

                  <div className="flex flex-wrap items-center gap-1.5 shrink-0">
                    <button
                      type="button"
                      disabled={analyzingId === doc.document_id}
                      onClick={() => void handleAnalyze(doc)}
                      className="inline-flex items-center gap-1 rounded-sm border border-[#D94E28] bg-[#FDF0ED] px-2.5 py-1 text-xs font-medium text-[#A53518] hover:bg-[#F9DFD8] disabled:opacity-60"
                    >
                      <Sparkles className="h-3.5 w-3.5" />
                      {analyzingId === doc.document_id ? 'Analyzing...' : 'Analyze with AI'}
                    </button>
                    {['customs', 'freight_forwarder', 'exporter', 'shipping_liner', 'airline'].includes(
                      user.role
                    ) &&
                      doc.status !== 'SUPERSEDED' && (
                        <>
                          <button
                            type="button"
                            disabled={reviewingId === doc.document_id}
                            onClick={() => void handleReviewDecision(doc, 'APPROVED')}
                            className="inline-flex items-center gap-1 rounded-sm border border-[#28734D] bg-white px-2.5 py-1 text-xs font-medium text-[#28734D] hover:bg-[#EBF5EF] disabled:opacity-60"
                          >
                            Approve
                          </button>
                          <button
                            type="button"
                            disabled={reviewingId === doc.document_id}
                            onClick={() => void handleReviewDecision(doc, 'REJECTED')}
                            className="inline-flex items-center gap-1 rounded-sm border border-[#C44835] bg-white px-2.5 py-1 text-xs font-medium text-[#C44835] hover:bg-[#FDF0ED] disabled:opacity-60"
                          >
                            Reject
                          </button>
                        </>
                      )}
                    <button
                      type="button"
                      onClick={() => void handlePreview(doc)}
                      className="inline-flex items-center gap-1 rounded-sm border border-[#DDD8D0] bg-white px-2.5 py-1 text-xs text-[#1A1A1A] hover:bg-[#FAF8F5]"
                    >
                      <Eye className="h-3.5 w-3.5" />
                      Preview
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleDownload(doc)}
                      className="inline-flex items-center gap-1 rounded-sm border border-[#DDD8D0] bg-white px-2.5 py-1 text-xs text-[#1A1A1A] hover:bg-[#FAF8F5]"
                    >
                      <Download className="h-3.5 w-3.5" />
                      Download
                    </button>
                    <button
                      type="button"
                      onClick={() => openEditModal(doc)}
                      className="inline-flex items-center gap-1 rounded-sm border border-[#DDD8D0] bg-white px-2.5 py-1 text-xs text-[#1A1A1A] hover:bg-[#FAF8F5]"
                    >
                      <Edit3 className="h-3.5 w-3.5" />
                      Correct / Share
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleShareInChat(doc)}
                      className="inline-flex items-center gap-1 rounded-sm border border-[#DDD8D0] bg-white px-2.5 py-1 text-xs text-[#1A1A1A] hover:bg-[#FAF8F5]"
                    >
                      <MessageSquare className="h-3.5 w-3.5" />
                      Attach in Chat
                    </button>
                    {canDelete && (
                      <button
                        type="button"
                        onClick={() => void handleDelete(doc)}
                        className="inline-flex items-center gap-1 rounded-sm border border-[#EBBAB0] bg-white px-2.5 py-1 text-xs text-[#B42318] hover:bg-[#FDF0ED]"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
                        Delete
                      </button>
                    )}
                  </div>
                </div>

                {/* AI Comparison & Extracted Fields */}
                {(Object.keys(doc.extracted_fields ?? {}).length > 0 ||
                  (doc.field_comparison ?? []).length > 0) && (
                  <div className="border-t border-[#EAE6DF] pt-2.5 text-xs space-y-2">
                    <div className="flex flex-wrap items-center gap-3">
                      <span className="font-medium text-[#1A1A1A]">
                        AI Processing: {doc.ai_processing_status || 'processed'}
                      </span>
                      {mismatches.length > 0 ? (
                        <span className="inline-flex items-center gap-1 text-[#B42318] font-medium">
                          <AlertTriangle className="h-3.5 w-3.5" />
                          {mismatches.length} mismatch(es) vs shipment record
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-[#28734D]">
                          <CheckCircle2 className="h-3.5 w-3.5" />
                          No shipment mismatches detected
                        </span>
                      )}
                      <span className="text-[11px] text-[#77736D]">
                        {doc.ai_disclaimer ||
                          'AI extraction assists review only and does not constitute legal verification.'}
                      </span>
                    </div>

                    {doc.field_comparison && doc.field_comparison.length > 0 && (
                      <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-3">
                        {doc.field_comparison.map((c) => (
                          <div
                            key={c.field}
                            className={`rounded-sm border px-2.5 py-1.5 text-[11px] ${
                              c.status === 'mismatch'
                                ? 'border-[#EBBAB0] bg-[#FDF0ED] text-[#B42318]'
                                : c.status === 'match'
                                  ? 'border-[#B7DFC7] bg-[#F2FBF6] text-[#1F5D3D]'
                                  : 'border-[#EAE6DF] bg-[#FAF8F5] text-[#77736D]'
                            }`}
                          >
                            <span className="font-semibold uppercase">{c.field}:</span>{' '}
                            {c.extracted_value ? c.extracted_value : 'Missing in document'}
                            {c.status === 'mismatch' && c.shipment_value
                              ? ` (Shipment: ${c.shipment_value})`
                              : ''}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Preview Modal */}
      {previewUrl && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-4xl bg-white border border-[#DDD8D0] p-4 space-y-3">
            <div className="flex items-center justify-between border-b border-[#DDD8D0] pb-2">
              <h3 className="font-serif text-base font-semibold text-[#1A1A1A]">{previewTitle}</h3>
              <button
                type="button"
                onClick={() => {
                  URL.revokeObjectURL(previewUrl);
                  setPreviewUrl(null);
                }}
                className="p-1 text-[#77736D] hover:text-[#1A1A1A]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>
            {previewMime.startsWith('image/') ? (
              <img src={previewUrl} alt={previewTitle} className="max-h-[70vh] mx-auto object-contain" />
            ) : (
              <iframe title={previewTitle} src={previewUrl} className="h-[70vh] w-full border border-[#EAE6DF]" />
            )}
          </div>
        </div>
      )}

      {/* Correct / Share Modal */}
      {editingDoc && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4">
          <div className="w-full max-w-lg bg-white border border-[#DDD8D0] p-5 space-y-4">
            <div className="flex items-center justify-between border-b border-[#DDD8D0] pb-2">
              <h3 className="font-serif text-lg font-semibold text-[#1A1A1A]">
                Correct Type & Sharing
              </h3>
              <button
                type="button"
                onClick={() => setEditingDoc(null)}
                className="p-1 text-[#77736D] hover:text-[#1A1A1A]"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                Document Type
              </label>
              <select
                value={editType}
                onChange={(e) => setEditType(e.target.value as EcosystemDocumentType)}
                className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] px-3 py-2 text-xs"
              >
                {Object.entries(DOCUMENT_TYPE_LABELS).map(([val, lbl]) => (
                  <option key={val} value={val}>
                    {lbl} ({getSimplifiedCategory(val as EcosystemDocumentType)})
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                Share with Shipment Stakeholders
              </label>
              <div className="flex flex-wrap gap-3 text-xs">
                {SHAREABLE_PARTNERS.map((p) => {
                  const checked = editShared.includes(p.key);
                  return (
                    <label key={p.key} className="inline-flex items-center gap-1.5">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={(e) => {
                          if (e.target.checked) {
                            setEditShared((prev) => Array.from(new Set([...prev, p.key])));
                          } else {
                            setEditShared((prev) => prev.filter((x) => x !== p.key));
                          }
                        }}
                      />
                      {p.label}
                    </label>
                  );
                })}
              </div>
            </div>

            <div>
              <label className="block text-xs font-medium text-[#1A1A1A] mb-1">
                Extracted Fields (JSON)
              </label>
              <textarea
                rows={4}
                value={editFieldsJson}
                onChange={(e) => setEditFieldsJson(e.target.value)}
                className="w-full rounded-sm border border-[#DDD8D0] bg-[#FAF8F5] p-2 font-mono text-xs"
              />
            </div>

            <div className="flex justify-end gap-2 pt-2 border-t border-[#DDD8D0]">
              <button
                type="button"
                onClick={() => setEditingDoc(null)}
                className="rounded-sm border border-[#DDD8D0] px-3 py-1.5 text-xs text-[#4F4B45]"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={savingEdit}
                onClick={() => void saveEdit()}
                className="rounded-sm bg-[#D94E28] px-4 py-1.5 text-xs font-medium text-white hover:bg-[#BC3E22] disabled:opacity-60"
              >
                {savingEdit ? 'Saving...' : 'Save Changes'}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
};
