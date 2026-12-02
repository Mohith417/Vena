import Nav from "./components/Nav";
import Hero from "./components/Hero";
import Manifesto from "./components/Manifesto";
import Capabilities from "./components/Capabilities";
import Studio from "./components/Studio";
import Footer from "./components/Footer";

export default function App() {
  return (
    <div className="grain relative min-h-screen bg-void">
      <Nav />
      <main>
        <Hero />
        <Manifesto />
        <Capabilities />
        <Studio />
      </main>
      <Footer />
    </div>
  );
}
