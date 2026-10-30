import { SignUp } from '@clerk/nextjs';
import type { Metadata } from 'next';

export const metadata: Metadata = {
  title: 'Create Account — Sandesh AI',
  description: 'Create your Sandesh AI workspace and turn outreach into opportunity.',
};

export default function SignUpPage() {
  return (
    <div className="w-full">
      <div className="mb-6 text-center">
        <h2 className="text-2xl font-bold text-gray-900 tracking-tight">
          Create your Sandesh AI workspace
        </h2>
        <p className="text-sm text-gray-500 mt-1">
          Turn outreach into opportunity with AI-powered sales intelligence.
        </p>
      </div>

      <SignUp
        fallbackRedirectUrl="/dashboard"
        appearance={({
          layout: {
            logoPlacement: 'none',
            socialButtonsVariant: 'blockButton',
            socialButtonsPlacement: 'top',
            showOptionalFields: false,
          },
          variables: {
            colorPrimary: '#4f46e5',
            colorBackground: '#ffffff',
            colorDanger: '#dc2626',
            colorSuccess: '#16a34a',
            borderRadius: '10px',
            fontFamily: '"Inter", system-ui, sans-serif',
            fontSize: '15px',
          },
          elements: {
            rootBox: 'w-full',
            card: 'w-full shadow-none bg-transparent border-none p-0',
            cardBox: 'w-full',
            header: 'hidden',
            socialButtonsBlockButton: [
              'w-full h-11 rounded-xl font-medium text-sm',
              'bg-white border border-gray-200 hover:bg-gray-50 hover:border-gray-300',
              'shadow-sm transition-all duration-150 gap-3',
              '[&>span]:!text-gray-800 [&_span]:!text-gray-800',
            ].join(' '),
            socialButtonsBlockButtonText: '!text-gray-800 font-medium text-[14px]',
            socialButtonsBlockButtonArrow: 'hidden',
            dividerRow: 'my-5',
            dividerLine: 'bg-gray-200',
            dividerText: 'text-gray-400 text-xs font-medium',
            formFieldLabel: 'text-gray-700 text-[13px] font-medium mb-1',
            formFieldInput: [
              'bg-gray-50 border border-gray-200 text-gray-900',
              'rounded-xl text-[15px] placeholder:text-gray-400',
              'focus:border-indigo-500 focus:bg-white focus:ring-2 focus:ring-indigo-500/15',
              'transition-all duration-150',
            ].join(' '),
            formFieldInputShowPasswordButton: 'text-gray-400 hover:text-gray-600',
            formButtonPrimary: [
              'w-full h-11 bg-indigo-600 hover:bg-indigo-700 active:bg-indigo-800',
              'text-white font-semibold text-[15px] rounded-xl',
              'shadow-md shadow-indigo-500/20 hover:shadow-lg hover:shadow-indigo-500/30',
              'transition-all duration-150',
            ].join(' '),
            footerActionLink: 'text-indigo-600 hover:text-indigo-700 font-semibold',
            footerActionText: 'text-gray-500 text-sm',
            formFieldErrorText: 'text-red-500 text-[13px] mt-1',
            formFieldSuccessText: 'text-green-600 text-[13px] mt-1',
            alertText: 'text-red-700 text-sm',
            alert: 'bg-red-50 border border-red-200 rounded-xl p-3',
            otpCodeFieldInput: [
              'bg-gray-50 border border-gray-200 text-gray-900 text-xl font-mono',
              'rounded-xl text-center w-11 h-12',
              'focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/15',
            ].join(' '),
            identityPreviewEditButton: 'text-indigo-600 hover:text-indigo-700',
            backLink: 'text-indigo-600 hover:text-indigo-700',
            formResendCodeLink: 'text-indigo-600 hover:text-indigo-700 text-sm',
          },
        } as any)}
      />
    </div>
  );
}
