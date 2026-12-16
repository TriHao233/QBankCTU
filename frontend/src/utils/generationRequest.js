export function buildGenerationRequest({
  documentId,
  questionPlan,
  teacherInstruction,
  targetHeading,
  sourceMode,
  modelProvider,
  timings,
  pipelineStartedAt,
  now,
  runMode = 'NOW',
  neededBy = '',
}) {
  const firstPlanItem = questionPlan[0];
  const instruction = teacherInstruction.trim() || undefined;
  const overnight = runMode === 'OVERNIGHT';

  return {
    document_id: documentId,
    bloom_level: firstPlanItem.bloom_level,
    difficulty: firstPlanItem.difficulty,
    question_type: firstPlanItem.question_type,
    num_questions: firstPlanItem.num_questions,
    ...(firstPlanItem.primary_clo_id ? { primary_clo_id: firstPlanItem.primary_clo_id } : {}),
    question_plan: questionPlan,
    instruction,
    ...(targetHeading?.trim() ? { target_heading: targetHeading.trim() } : {}),
    ...(modelProvider ? { model_provider: modelProvider, code_model_provider: modelProvider } : {}),
    run_mode: overnight ? 'OVERNIGHT' : 'NOW',
    ...(overnight && neededBy ? { needed_by: neededBy } : {}),
    client_telemetry: {
      source_mode: sourceMode,
      document_reused: timings.documentMs === 'reused',
      upload_ms: timings.uploadMs,
      ocr_ms: timings.ocrMs,
      chunk_ms: timings.chunkMs,
      elapsed_before_generate_ms: Math.round(now() - pipelineStartedAt),
    },
  };
}
