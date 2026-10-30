/**
 * Public Plans & Pricing Client  Sandesh AI
 */

import { apiRequest } from './client';

export interface Plan {
  id: string;
  code: string;
  name: string;
  description: string;
  currency: string;
  monthly_price: number;
  yearly_price?: number;
  trial_days?: number;
  features: Record<string, number | null>;
}

export async function getPublicPlans(): Promise<Plan[]> {
  return apiRequest<Plan[]>('/plans');
}
