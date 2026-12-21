import {
  getGrowthSimulationResult,
  getJobSimulationResult,
  getSimulationHistory,
} from "./api/client";

export async function getLatestStudentResult(studentId: string, token: string) {
  const [growth, job, history] = await Promise.all([
    getGrowthSimulationResult(studentId, token),
    getJobSimulationResult(studentId, token),
    getSimulationHistory(studentId, token),
  ]);
  const latest = [...history].sort(
    (a, b) => Date.parse(b.createdAt) - Date.parse(a.createdAt),
  )[0];
  return latest?.simulationType === "job" ? (job ?? growth) : (growth ?? job);
}
