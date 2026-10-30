'use client';

// Mock auth client fallback for development / template usage
export const authClient = {
  useSession: () => ({ data: null, isPending: false }),
  signIn: async () => {},
  signUp: async () => {},
  signOut: async () => {},
  forgetPassword: async () => {},
  resetPassword: async () => {},
};

export const {
  useSession,
  signIn,
  signUp,
  signOut,
  forgetPassword,
  resetPassword,
} = authClient;

