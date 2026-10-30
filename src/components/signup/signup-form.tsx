'use client';

import RevealAnimation from '@/src/components/animation/reveal-animation';
import { FacebookBrandIcon, GoogleIcon } from '@/src/components/shared/icon';
import { SubmitPrimary } from '@/src/components/shared/ui/button/submit-primary';
import { setLocalSession } from '@/src/lib/auth-helpers';
import Image from 'next/image';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { useState, FormEvent } from 'react';

const SignupForm = () => {
  const router = useRouter();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setLoading(true);
    setError(null);

    try {
      if (!email || !password || !confirmPassword) {
        throw new Error('Please fill in all required fields.');
      }
      if (password !== confirmPassword) {
        throw new Error('Passwords do not match.');
      }
      if (password.length < 8) {
        throw new Error('Password must be at least 8 characters long.');
      }

      const { register } = await import('@/src/lib/api/auth');
      const { setToken, setLocalSession } = await import('@/src/lib/auth-helpers');

      const res = await register({
        name: email.split('@')[0],
        email,
        password,
      });

      if (res.access_token) {
        setToken(res.access_token);
      }

      setLocalSession({
        id: res.user?.id || 'usr_' + Date.now(),
        email: res.user?.email || email,
        name: res.user?.name || email.split('@')[0],
        organizationId: res.user?.organization_id || '00000000-0000-0000-0000-000000000001',
        workspaceId: res.user?.workspace_id || '00000000-0000-0000-0000-000000000001',
      });

      router.push('/onboarding');
    } catch (err: unknown) {
      if (err instanceof Error) {
        setError(err.message);
      } else {
        setError('Signup failed. Please try again.');
      }
    } finally {
      setLoading(false);
    }
  };

  return (
    <section className="pt-34 pb-12 2xl:pt-44">
      <div className="main-container">
        <div className="from-background-6/95 to-background-5 mx-auto w-full rounded-lg bg-linear-to-br bg-cover bg-center bg-no-repeat p-4 bg-blend-lighten lg:p-20 xl:p-28 2xl:p-39">
          <div className="flex flex-col items-stretch justify-center gap-y-12 lg:flex-row lg:gap-x-8 2xl:gap-x-12">
            <div className="w-full space-y-8 lg:w-1/2 xl:w-auto">
              <div className="space-y-3 text-center lg:text-left">
                <RevealAnimation delay={0.1} instant>
                  <h2 className="text-is-heading-2 font-normal text-white">Create your account</h2>
                </RevealAnimation>
                <RevealAnimation delay={0.2} instant>
                  <p className="font-inter-tight text-tagline-2 mx-auto w-full max-w-[330px] text-center font-normal text-white/60 lg:mx-0 lg:text-left">
                    Start automating your sales pipeline with AI lead intelligence and personalized outreach sequences.
                  </p>
                </RevealAnimation>
              </div>
              <RevealAnimation delay={0.3} instant>
                <div className="hidden h-fit w-full max-w-[509px] flex-1 flex-col lg:flex">
                  <figure className="block h-full overflow-hidden rounded-lg">
                    <Image
                      src="/images/opai-img-267.png"
                      alt="signup-hero"
                      width={509}
                      height={450}
                      className="size-full object-cover"
                    />
                  </figure>
                </div>
              </RevealAnimation>
            </div>

            <RevealAnimation delay={0.3} instant>
              <div className="bg-background-6 w-full flex-1 rounded-lg p-6 sm:p-8 md:p-11 lg:min-h-[577px] lg:w-1/2 xl:w-full xl:max-w-[460px]">
                {error && (
                  <div className="mb-4 rounded-md bg-opai-red/10 border border-opai-red/30 p-3 text-tagline-3 text-opai-red">
                    {error}
                  </div>
                )}
                <form onSubmit={handleSubmit}>
                  <fieldset className="mb-4 space-y-2 md:mb-6">
                    <label htmlFor="email" className="text-tagline-2 block font-normal text-white/90">
                      Work email
                    </label>
                    <input
                      type="email"
                      id="email"
                      required
                      name="email"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      placeholder="alex@company.com"
                      className="border-stroke-1/11 text-tagline-3 placeholder:text-tagline-3 bg-background-5 focus-visible:border-stroke-1/50 block w-full rounded-md border px-[18px] py-2.5 font-normal text-white/90 placeholder:text-white/60 focus:outline-none"
                    />
                  </fieldset>
                  <fieldset className="mb-4 space-y-2 md:mb-6">
                    <label
                      htmlFor="password"
                      className="text-tagline-2 block font-normal text-white/90"
                    >
                      Password
                    </label>
                    <input
                      type="password"
                      id="password"
                      required
                      name="password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="At least 8 characters"
                      className="border-stroke-1/11 text-tagline-3 placeholder:text-tagline-3 bg-background-5 focus-visible:border-stroke-1/50 block w-full rounded-md border px-[18px] py-2.5 font-normal text-white/90 placeholder:text-white/60 focus:outline-none"
                    />
                  </fieldset>
                  <fieldset className="mb-4 space-y-2 md:mb-6">
                    <label
                      htmlFor="confirm-password"
                      className="text-tagline-2 block font-normal text-white/90"
                    >
                      Confirm Password
                    </label>
                    <input
                      type="password"
                      id="confirm-password"
                      required
                      name="confirm-password"
                      value={confirmPassword}
                      onChange={(e) => setConfirmPassword(e.target.value)}
                      placeholder="Re-enter password"
                      className="border-stroke-1/11 text-tagline-3 placeholder:text-tagline-3 bg-background-5 focus-visible:border-stroke-1/50 block w-full rounded-md border px-[18px] py-2.5 font-normal text-white/90 placeholder:text-white/60 focus:outline-none"
                    />
                  </fieldset>

                  <div className="w-full [&>button]:w-full [&>button]:py-2.5!">
                    <SubmitPrimary type="submit" disabled={loading}>
                      {loading ? 'Creating Account...' : 'Get Started Free'}
                    </SubmitPrimary>
                  </div>
                </form>

                <div className="py-6">
                  <p className="text-tagline-4 relative px-2 text-center font-normal text-white/90 before:absolute before:top-1/2 before:left-[30%] before:block before:h-px before:w-[43px] before:-translate-y-1/2 before:bg-[linear-gradient(270deg,rgba(210,223,240,0.40)_0%,rgba(210,223,240,0.00)_78.71%)] before:content-[''] after:absolute after:top-1/2 after:right-[30%] after:block after:h-px after:w-[43px] after:-translate-y-1/2 after:rotate-180 after:bg-[linear-gradient(270deg,rgba(210,223,240,0.40)_0%,rgba(210,223,240,0.00)_78.71%)] after:content-[''] max-[376px]:before:left-[26%] max-[376px]:after:right-[26%] sm:before:left-[33%] sm:after:right-[33%] md:before:left-[40%] md:after:right-[40%] lg:before:left-[29%] lg:after:right-[29%] xl:before:left-[33%] xl:after:right-[33%]">
                    Or
                  </p>
                </div>

                <div className="space-y-4 md:space-y-6">
                  <button
                    type="button"
                    onClick={() => {
                      setLocalSession({ id: 'usr_google', email: 'demo@google.com', name: 'Demo User' });
                      router.push('/onboarding');
                    }}
                    className="border-stroke-3/25 hover:bg-stroke-3/25 group flex w-full items-center justify-center gap-2 rounded-md border px-8 py-3 transition-all duration-300 ease-in-out cursor-pointer"
                  >
                    <span className="size-6">
                      <GoogleIcon className="size-6" />
                    </span>
                    <span className="text-tagline-3 font-normal text-nowrap text-white/90">
                      Continue with Google
                    </span>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setLocalSession({ id: 'usr_fb', email: 'demo@meta.com', name: 'Demo User' });
                      router.push('/onboarding');
                    }}
                    className="border-stroke-3/25 hover:bg-stroke-3/25 group flex w-full items-center justify-center gap-2 rounded-md border px-8 py-3 transition-all duration-300 ease-in-out cursor-pointer"
                  >
                    <span className="size-6">
                      <FacebookBrandIcon className="size-6" />
                    </span>
                    <span className="text-tagline-3 font-normal text-nowrap text-white/90">
                      Continue with Facebook
                    </span>
                  </button>
                </div>

                <p className="text-tagline-3 mt-4 text-center font-normal text-white/60">
                  Already have an account?{' '}
                  <Link
                    href="/login"
                    className="font-medium text-white/90 underline underline-offset-2 hover:text-white"
                  >
                    Log in
                  </Link>
                </p>
              </div>
            </RevealAnimation>
          </div>
        </div>
      </div>
    </section>
  );
};

export default SignupForm;
