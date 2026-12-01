// Interview lifecycle state machine for text and voice answers.
import { useCallback, useEffect, useRef, useState } from "react";
import {
  endSession,
  getInterview,
  getNextQuestion,
  getQuestionProgress,
  retryAnswerEvaluation as retrySavedAnswerEvaluation,
  skipQuestion as skipPendingQuestion,
  startSession,
  submitAnswer as saveAnswer,
} from "../services/interviewService.js";

function getErrorMessage(error) {
  return error.response?.data?.error?.message
    || error.response?.data?.detail
    || error.message
    || "Something went wrong.";
}

export default function useInterview(sessionId) {
  const [state, setState] = useState({
    phase: "loading",
    session: null,
    question: null,
    answer: "",
    evaluation: null,
    evaluationErrorCode: null,
    followupErrorCode: null,
    followupQuestion: null,
    answerId: null,
    isLastQuestion: false,
    progress: {
      answered_count: 0,
      skipped_count: 0,
      completed_count: 0,
      total: 0,
    },
    saved: false,
    elapsedSeconds: 0,
    questionStartedAt: null,
    error: "",
  });
  const startRequest = useRef(null);
  const submitInProgress = useRef(false);

  const start = useCallback(async () => {
    if (startRequest.current?.sessionId === sessionId) {
      return startRequest.current.promise;
    }
    const requestId = Symbol(sessionId);
    setState({
      phase: "loading",
      session: null,
      question: null,
      answer: "",
      evaluation: null,
      evaluationErrorCode: null,
      followupErrorCode: null,
      followupQuestion: null,
      answerId: null,
      isLastQuestion: false,
      progress: {
        answered_count: 0,
        skipped_count: 0,
        completed_count: 0,
        total: 0,
      },
      saved: false,
      elapsedSeconds: 0,
      questionStartedAt: null,
      error: "",
    });

    const promise = (async () => {
      try {
        let session = await getInterview(sessionId);
        if (session.status === "created") {
          session = await startSession(sessionId);
        }
        if (startRequest.current?.id !== requestId) return;
        if (session.status === "completed") {
          setState({
            phase: "completed",
            session,
            question: null,
            answer: "",
            evaluation: null,
            evaluationErrorCode: null,
            followupErrorCode: null,
            followupQuestion: null,
            answerId: null,
            isLastQuestion: false,
            progress: {
              answered_count: 0,
              skipped_count: 0,
              completed_count: 0,
              total: session.total_questions,
            },
            saved: false,
            elapsedSeconds: 0,
            questionStartedAt: null,
            error: "",
          });
          return;
        }

        const progress = await getQuestionProgress(sessionId);
        const question = await getNextQuestion(sessionId);
        if (startRequest.current?.id !== requestId) return;
        setState({
          phase: question?.is_followup ? "followup" : question ? "question_shown" : "completed",
          session,
          question,
          answer: "",
          evaluation: null,
          evaluationErrorCode: null,
          followupErrorCode: null,
          followupQuestion: null,
          answerId: null,
          isLastQuestion: false,
          progress,
          saved: false,
          questionStartedAt: question ? Date.now() : null,
          elapsedSeconds: 0,
          error: "",
        });
      } catch (error) {
        if (startRequest.current?.id !== requestId) return;
        setState({
          phase: "error",
          session: null,
          question: null,
          answer: "",
          evaluation: null,
          evaluationErrorCode: null,
          followupErrorCode: null,
          followupQuestion: null,
          answerId: null,
          isLastQuestion: false,
          progress: {
            answered_count: 0,
            skipped_count: 0,
            completed_count: 0,
            total: 0,
          },
          saved: false,
          elapsedSeconds: 0,
          questionStartedAt: null,
          error: getErrorMessage(error),
        });
      } finally {
        if (startRequest.current?.id === requestId) {
          startRequest.current = null;
        }
      }
    })();

    startRequest.current = { id: requestId, sessionId, promise };
    return promise;
  }, [sessionId]);

  const updateAnswer = useCallback((answer) => {
    setState((current) => ({
      ...current,
      answer,
      phase:
        current.question &&
        !current.saved &&
        !["submitting", "skipping"].includes(current.phase)
          ? "answering"
          : current.phase,
    }));
  }, []);

  const submit = useCallback(async (submission = {}) => {
    const answerText = submission.text ?? state.answer;
    if (
      submitInProgress.current ||
      !state.question ||
      state.saved ||
      !answerText.trim()
    ) {
      return;
    }

    submitInProgress.current = true;
    const timeTaken = state.questionStartedAt
      ? Math.max(0, Math.floor((Date.now() - state.questionStartedAt) / 1000))
      : state.elapsedSeconds;
    setState((current) => ({
      ...current,
      phase: "submitting",
      error: "",
    }));

    try {
      const answerRequest = {
        text: answerText,
        time_taken_seconds: timeTaken,
      };
      if (submission.inputType === "voice") {
        answerRequest.input_type = "voice";
        if (submission.audioPath) {
          answerRequest.audio_path = submission.audioPath;
        }
      }
      const result = await saveAnswer(sessionId, state.question.id, answerRequest);
      setState((current) => ({
        ...current,
        phase: "answer_saved",
        saved: true,
        evaluation: result.evaluation,
        evaluationErrorCode: result.evaluation_error_code,
        followupErrorCode: result.followup_error_code,
        followupQuestion: result.followup_question,
        answerId: result.answer.id,
        isLastQuestion: result.is_last_question,
        progress: {
          answered_count: result.progress.answered_count,
          skipped_count: result.progress.skipped_count,
          completed_count: result.progress.completed_count,
          total: result.progress.total,
        },
        questionStartedAt: null,
        error: result.evaluation_error_code
          ? "Your answer was saved, but evaluation failed. Retry evaluation."
          : result.followup_error_code
            ? "Your answer was evaluated, but a follow-up could not be prepared."
            : "",
      }));
    } catch (error) {
      setState((current) => ({
        ...current,
        phase: "error",
        error: getErrorMessage(error),
      }));
    } finally {
      submitInProgress.current = false;
    }
  }, [
    sessionId,
    state.answer,
    state.elapsedSeconds,
    state.question,
    state.questionStartedAt,
    state.saved,
  ]);

  const retryEvaluation = useCallback(async () => {
    if (
      submitInProgress.current ||
      !state.answerId ||
      !state.evaluationErrorCode
    ) {
      return;
    }

    submitInProgress.current = true;
    setState((current) => ({ ...current, phase: "retrying", error: "" }));
    try {
      const result = await retrySavedAnswerEvaluation(state.answerId);
      setState((current) => ({
        ...current,
        phase: "answer_saved",
        evaluation: result.evaluation,
        evaluationErrorCode: result.evaluation_error_code,
        followupErrorCode: result.followup_error_code,
        followupQuestion: result.followup_question,
        isLastQuestion: result.is_last_question,
        progress: {
          answered_count: result.progress.answered_count,
          skipped_count: result.progress.skipped_count,
          completed_count: result.progress.completed_count,
          total: result.progress.total,
        },
        error: result.evaluation_error_code
          ? "Evaluation is still unavailable. Please retry."
          : result.followup_error_code
            ? "Your answer was evaluated, but a follow-up could not be prepared."
            : "",
      }));
    } catch (error) {
      setState((current) => ({
        ...current,
        phase: "answer_saved",
        error: getErrorMessage(error),
      }));
    } finally {
      submitInProgress.current = false;
    }
  }, [state.answerId, state.evaluationErrorCode]);

  const skip = useCallback(async () => {
    if (submitInProgress.current || !state.question || state.saved) return;

    submitInProgress.current = true;
    setState((current) => ({
      ...current,
      phase: "skipping",
      error: "",
    }));

    try {
      const progress = await skipPendingQuestion(sessionId, state.question.id);
      setState((current) => ({
        ...current,
        phase: "loading",
        question: null,
        answer: "",
        progress,
        questionStartedAt: null,
        elapsedSeconds: 0,
      }));
      const question = await getNextQuestion(sessionId);
      setState((current) => ({
        ...current,
        phase: question?.is_followup
          ? "followup"
          : question
            ? "question_shown"
            : "completed",
        question,
        answer: "",
        evaluation: null,
        evaluationErrorCode: null,
        followupErrorCode: null,
        followupQuestion: null,
        answerId: null,
        isLastQuestion: false,
        progress,
        saved: false,
        questionStartedAt: question ? Date.now() : null,
        elapsedSeconds: 0,
        error: "",
      }));
    } catch (error) {
      setState((current) => ({
        ...current,
        phase: "error",
        error: getErrorMessage(error),
      }));
    } finally {
      submitInProgress.current = false;
    }
  }, [sessionId, state.question, state.saved]);

  const nextQuestion = useCallback(async () => {
    if (!state.saved || submitInProgress.current) return;
    submitInProgress.current = true;
    setState((current) => ({ ...current, phase: "loading", error: "" }));
    try {
      const question = await getNextQuestion(sessionId);
      setState((current) => ({
        ...current,
        phase: question?.is_followup ? "followup" : question ? "question_shown" : "completed",
        question,
        answer: "",
        evaluation: null,
        evaluationErrorCode: null,
        followupErrorCode: null,
        followupQuestion: null,
        answerId: null,
        isLastQuestion: false,
        saved: false,
        questionStartedAt: question ? Date.now() : null,
        elapsedSeconds: 0,
      }));
    } catch (error) {
      setState((current) => ({
        ...current,
        phase: "error",
        error: getErrorMessage(error),
      }));
    } finally {
      submitInProgress.current = false;
    }
  }, [sessionId, state.saved]);

  const finish = useCallback(async () => {
    if (
      submitInProgress.current ||
      ["submitting", "skipping", "retrying"].includes(state.phase) ||
      state.session?.status === "completed"
    ) {
      return;
    }
    submitInProgress.current = true;
    setState((current) => ({ ...current, phase: "loading", error: "" }));
    try {
      const session = await endSession(sessionId);
      setState((current) => ({
        ...current,
        phase: "completed",
        session,
        question: null,
        questionStartedAt: null,
      }));
    } catch (error) {
      setState((current) => ({
        ...current,
        phase: "error",
        error: getErrorMessage(error),
      }));
    } finally {
      submitInProgress.current = false;
    }
  }, [sessionId, state.phase, state.session]);

  const clearError = useCallback(() => {
    setState((current) => ({
      ...current,
      error: "",
      phase: current.question
        ? current.saved
          ? "answer_saved"
          : current.question.is_followup
            ? "followup"
            : "question_shown"
        : "error",
    }));
  }, []);

  useEffect(() => {
    if (
      state.questionStartedAt === null ||
      !["question_shown", "followup", "answering"].includes(state.phase)
    ) {
      return undefined;
    }
    const updateElapsed = () => {
      setState((current) => ({
        ...current,
        elapsedSeconds: Math.floor((Date.now() - current.questionStartedAt) / 1000),
      }));
    };
    const timerId = window.setInterval(updateElapsed, 1000);
    return () => window.clearInterval(timerId);
  }, [state.phase, state.questionStartedAt]);

  return {
    ...state,
    start,
    submit,
    retryEvaluation,
    skip,
    nextQuestion,
    finish,
    updateAnswer,
    clearError,
  };
}
