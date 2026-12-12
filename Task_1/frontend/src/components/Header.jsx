import { motion } from "framer-motion";
import { Languages, Sparkles } from "lucide-react";

function Header() {
  return (
    <motion.header
      initial={{ opacity: 0, y: -35 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.8, ease: "easeOut" }}
      className="relative z-20 w-full overflow-hidden border-b border-white/20 bg-white/80 shadow-lg shadow-blue-100/30 backdrop-blur-xl"
    >
      {/* Background effects */}
      <div className="pointer-events-none absolute -right-16 -top-24 h-48 w-48 rounded-full bg-blue-400/10 blur-3xl" />
      <div className="pointer-events-none absolute -left-16 -bottom-24 h-48 w-48 rounded-full bg-purple-400/10 blur-3xl" />

      <div className="relative mx-auto flex max-w-7xl items-center px-5 py-4 sm:px-8">
        {/* Logo */}
        <div className="flex items-center gap-3">
          <motion.div
            whileHover={{
              rotateY: 180,
              rotateX: 12,
              scale: 1.12,
            }}
            whileTap={{ scale: 0.92 }}
            transition={{ duration: 0.6 }}
            style={{
              perspective: 800,
              transformStyle: "preserve-3d",
            }}
            className="relative flex h-12 w-12 items-center justify-center rounded-2xl bg-gradient-to-br from-blue-500 via-indigo-600 to-purple-600 text-white shadow-xl shadow-blue-500/30"
          >
            <motion.div
              animate={{ rotate: [0, 8, -8, 0] }}
              transition={{
                duration: 5,
                repeat: Infinity,
                ease: "easeInOut",
              }}
            >
              <Languages size={27} strokeWidth={2.2} />
            </motion.div>

            {/* Glowing decoration */}
            <motion.span
              animate={{
                scale: [1, 1.5, 1],
                opacity: [0.7, 1, 0.7],
              }}
              transition={{ duration: 2, repeat: Infinity }}
              className="absolute -right-1 -top-1 h-3 w-3 rounded-full border-2 border-white bg-cyan-300"
            />
          </motion.div>

          {/* Brand name */}
          <div>
            <div className="flex items-center gap-2">
              <h1 className="bg-gradient-to-r from-blue-700 via-indigo-600 to-purple-600 bg-clip-text text-xl font-extrabold tracking-tight text-transparent sm:text-2xl">
                LinguaTranslate
              </h1>

              <motion.div
                animate={{ y: [0, -4, 0], rotate: [0, 10, 0] }}
                transition={{ duration: 2.5, repeat: Infinity }}
              >
                <Sparkles size={17} className="text-amber-400" />
              </motion.div>
            </div>

            <p className="text-xs font-medium tracking-wide text-slate-500 sm:text-sm">
              Break language barriers
            </p>
          </div>
        </div>
      </div>

      {/* Animated bottom gradient */}
      <motion.div
        initial={{ scaleX: 0 }}
        animate={{ scaleX: 1 }}
        transition={{ duration: 1.2, delay: 0.3 }}
        className="h-[2px] origin-left bg-gradient-to-r from-blue-500 via-purple-500 to-cyan-400"
      />
    </motion.header>
  );
}

export default Header;
