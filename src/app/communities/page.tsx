import type { Metadata } from "next";
import Link from "next/link";
import Image from "next/image";
import { COMMUNITIES } from "@/lib/constants";

export const metadata: Metadata = {
  title: "Compare Cusco & Sacred Valley Communities",
  description:
    "Compare homes in Cusco and the Sacred Valley. See how access to shops, historic streets and train connections can shape your property search.",
  alternates: { canonical: "/communities" },
};

const guideLink = "text-dark font-medium underline decoration-gold underline-offset-4 hover:decoration-dark";

export default function CommunitiesIndexPage() {
  return (
    <>
      {/* Hero */}
      <section className="bg-white pt-32 pb-12 sm:pt-40 sm:pb-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 text-center">
          <div className="flex items-center justify-center gap-3 mb-6">
            <span className="block w-8 h-px bg-gold" />
            <p className="text-gold text-[11px] font-semibold tracking-[0.3em] uppercase">
              Buyer’s guide
            </p>
            <span className="block w-8 h-px bg-gold" />
          </div>
          <h1 className="text-3xl sm:text-4xl lg:text-[44px] font-medium text-dark tracking-[-0.05em] leading-[1.02]">
            Compare Cusco and <span className="text-gold">the Sacred Valley</span>
          </h1>
          <p className="mt-6 text-medium-gray text-base sm:text-lg max-w-2xl mx-auto leading-relaxed">
            Which places belong on your shortlist? Start with the trips you or
            your guests would make most often. If you already have an area in mind,{" "}
            <Link href="/communities/peru" className={guideLink}>browse the towns and districts by region</Link>.
          </p>
        </div>
      </section>

      <section className="max-w-5xl mx-auto px-4 sm:px-6 lg:px-8 pb-12 sm:pb-16">
        <div className="grid md:grid-cols-3 gap-3 md:gap-10 border-t border-gray-200 py-7">
          <h2 className="text-[22px] font-medium text-dark tracking-tight leading-tight">An apartment in the city</h2>
          <p className="md:col-span-2 text-medium-gray leading-relaxed">
            <Link href="/communities/wanchaq" className={guideLink}>Wanchaq</Link>{" "}
            has modern apartments, wide streets and supermarkets. In{" "}
            <Link href="/communities/san-blas" className={guideLink}>San Blas</Link>,
            cobbled streets climb uphill from the Plaza de Armas past artisan workshops.
            On a viewing day, walk from the nearest grocery shop to each front door.
            Would you enjoy that walk carrying a week’s shopping?
          </p>
        </div>
        <div className="grid md:grid-cols-3 gap-3 md:gap-10 border-t border-gray-200 py-7">
          <h2 className="text-[22px] font-medium text-dark tracking-tight leading-tight">A home in the valley</h2>
          <p className="md:col-span-2 text-medium-gray leading-relaxed">
            <Link href="/communities/urubamba" className={guideLink}>Urubamba</Link>{" "}
            brings a daily market, banks and clinics together in one town.
            Nearby <Link href="/communities/yucay" className={guideLink}>Yucay</Link>{" "}
            is a quieter village with colonial buildings around its plaza.
            If you prefer Yucay, try the trip to Urubamba at the time you’d usually run errands.
          </p>
        </div>
        <div className="grid md:grid-cols-3 gap-3 md:gap-10 border-y border-gray-200 py-7">
          <h2 className="text-[22px] font-medium text-dark tracking-tight leading-tight">A place to host guests</h2>
          <p className="md:col-span-2 text-medium-gray leading-relaxed">
            For a small hotel, walk the route a guest would take with luggage.
            In <Link href="/communities/ollantaytambo" className={guideLink}>Ollantaytambo</Link>,
            start at the station for trains to Aguas Calientes. In Cusco’s{" "}
            <Link href="/communities/centro-historico" className={guideLink}>Centro Histórico</Link>,
            use the Plaza de Armas as your starting point. Our{" "}
            <Link href="/blog/hospitality-investment-opportunities-cusco-peru" className={guideLink}>
              guide to hospitality investment in Cusco and the Sacred Valley
            </Link>{" "}
            compares hotels, restaurants and lodges.
          </p>
        </div>
      </section>

      {/* Grid */}
      <section className="bg-white pb-24">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center gap-3 mb-6">
            <span className="block w-1.5 h-1.5 rounded-full bg-gold" />
            <p className="text-[11px] tracking-[0.3em] uppercase text-gold font-semibold">
              All {COMMUNITIES.length} community guides
            </p>
          </div>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
            {COMMUNITIES.map((c) => (
              <Link
                key={c.slug}
                href={`/communities/${c.slug}`}
                className="group relative block rounded-[18px] overflow-hidden aspect-[16/11] bg-dark"
              >
                <Image
                  src={c.image}
                  alt={`Homes in ${c.name}`}
                  fill
                  className="object-cover transition-transform duration-700 group-hover:scale-[1.06]"
                  sizes="(max-width: 640px) 100vw, (max-width: 1024px) 50vw, 33vw"
                />
                <div className="absolute inset-0 bg-gradient-to-t from-black/85 via-black/20 to-transparent" />
                <div className="absolute bottom-0 left-0 right-0 p-7">
                  <h2 className="text-white text-[22px] font-medium tracking-[-0.03em] leading-[1.05] mb-4">
                    {c.name}
                  </h2>
                  <span className="inline-flex items-center gap-2 text-white/90 text-sm font-medium border-b border-white/40 group-hover:border-gold group-hover:text-gold pb-1 transition-colors">
                    Read guide
                    <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" className="transition-transform group-hover:translate-x-1">
                      <line x1="5" y1="12" x2="19" y2="12" />
                      <polyline points="12 5 19 12 12 19" />
                    </svg>
                  </span>
                </div>
              </Link>
            ))}
          </div>
        </div>
      </section>
    </>
  );
}
