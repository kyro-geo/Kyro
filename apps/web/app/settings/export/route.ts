import { exportAccount } from "@/lib/api";

// API-40, BR-17: a copy of everything Kyro keeps for the account.
export async function GET(): Promise<Response> {
  return exportAccount();
}
