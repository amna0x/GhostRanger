import { Suspense, useEffect, useRef } from 'react';
import * as THREE from 'three';
import { Button } from './button';

export function GenerativeArtScene() {
    const mountRef = useRef(null);
    const lightRef = useRef(null);

    useEffect(() => {
        const currentMount = mountRef.current;

        if (!currentMount) {
            return undefined;
        }

        const scene = new THREE.Scene();
        const camera = new THREE.PerspectiveCamera(75, currentMount.clientWidth / currentMount.clientHeight, 0.1, 1000);
        camera.position.z = 3;

        const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
        renderer.setSize(currentMount.clientWidth, currentMount.clientHeight);
        renderer.setPixelRatio(window.devicePixelRatio);
        currentMount.appendChild(renderer.domElement);

        const readCssColor = (name: string, fallback: string) => {
            try {
                const raw = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
                if (!raw) return new THREE.Color(fallback);
                if (/^\d/.test(raw)) return new THREE.Color(`hsl(${raw})`);
                return new THREE.Color(raw);
            } catch {
                return new THREE.Color(fallback);
            }
        };

        const geometry = new THREE.IcosahedronGeometry(1.2, 64);
        const material = new THREE.ShaderMaterial({
            uniforms: {
                time: { value: 0 },
                pointLightPos: { value: new THREE.Vector3(0, 0, 5) },
                color: { value: readCssColor('--primary', '#3fbedf') },
            },
            vertexShader: `
        uniform float time;
        varying vec3 vNormal;
        varying vec3 vPosition;
        vec3 mod289(vec3 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
        vec4 mod289(vec4 x) { return x - floor(x * (1.0 / 289.0)) * 289.0; }
        vec4 permute(vec4 x) { return mod289(((x*34.0)+1.0)*x); }
        vec4 taylorInvSqrt(vec4 r) { return 1.79284291400159 - 0.85373472095314 * r; }
        float snoise(vec3 v) {
          const vec2 C = vec2(1.0/6.0, 1.0/3.0);
          const vec4 D = vec4(0.0, 0.5, 1.0, 2.0);
          vec3 i = floor(v + dot(v, C.yyy));
          vec3 x0 = v - i + dot(i, C.xxx);
          vec3 g = step(x0.yzx, x0.xyz);
          vec3 l = 1.0 - g;
          vec3 i1 = min(g.xyz, l.zxy);
          vec3 i2 = max(g.xyz, l.zxy);
          vec3 x1 = x0 - i1 + C.xxx;
          vec3 x2 = x0 - i2 + C.yyy;
          vec3 x3 = x0 - D.yyy;
          i = mod289(i);
          vec4 p = permute(permute(permute(i.z + vec4(0.0, i1.z, i2.z, 1.0)) + i.y + vec4(0.0, i1.y, i2.y, 1.0)) + i.x + vec4(0.0, i1.x, i2.x, 1.0));
          float n_ = 0.142857142857;
          vec3 ns = n_ * D.wyz - D.xzx;
          vec4 j = p - 49.0 * floor(p * ns.z * ns.z);
          vec4 x_ = floor(j * ns.z);
          vec4 y_ = floor(j - 7.0 * x_);
          vec4 x = x_ * ns.x + ns.yyyy;
          vec4 y = y_ * ns.x + ns.yyyy;
          vec4 h = 1.0 - abs(x) - abs(y);
          vec4 b0 = vec4(x.xy, y.xy);
          vec4 b1 = vec4(x.zw, y.zw);
          vec4 s0 = floor(b0) * 2.0 + 1.0;
          vec4 s1 = floor(b1) * 2.0 + 1.0;
          vec4 sh = -step(h, vec4(0.0));
          vec4 a0 = b0.xzyw + s0.xzyw * sh.xxyy;
          vec4 a1 = b1.xzyw + s1.xzyw * sh.zzww;
          vec3 p0 = vec3(a0.xy, h.x);
          vec3 p1 = vec3(a0.zw, h.y);
          vec3 p2 = vec3(a1.xy, h.z);
          vec3 p3 = vec3(a1.zw, h.w);
          vec4 norm = taylorInvSqrt(vec4(dot(p0, p0), dot(p1, p1), dot(p2, p2), dot(p3, p3)));
          p0 *= norm.x; p1 *= norm.y; p2 *= norm.z; p3 *= norm.w;
          vec4 m = max(0.6 - vec4(dot(x0, x0), dot(x1, x1), dot(x2, x2), dot(x3, x3)), 0.0);
          m = m * m;
          return 42.0 * dot(m * m, vec4(dot(p0, x0), dot(p1, x1), dot(p2, x2), dot(p3, x3)));
        }
        void main() {
          vNormal = normal;
          vPosition = position;
          float displacement = snoise(position * 2.0 + time * 0.5) * 0.2;
          vec3 newPosition = position + normal * displacement;
          gl_Position = projectionMatrix * modelViewMatrix * vec4(newPosition, 1.0);
        }
      `,
            fragmentShader: `
        uniform vec3 color;
        uniform vec3 pointLightPosition;
        varying vec3 vNormal;
        varying vec3 vPosition;
        void main() {
          vec3 normal = normalize(vNormal);
          vec3 lightDir = normalize(pointLightPosition - vPosition);
          float diffuse = max(dot(normal, lightDir), 0.0);
          float fresnel = 1.0 - dot(normal, vec3(0.0, 0.0, 1.0));
          fresnel = pow(fresnel, 2.0);
          vec3 finalColor = color * diffuse + color * fresnel * 0.5;
          gl_FragColor = vec4(finalColor, 1.0);
        }
      `,
            wireframe: true,
        });

        const mesh = new THREE.Mesh(geometry, material);
        scene.add(mesh);

        const pointLight = new THREE.PointLight(0xffffff, 1, 100);
        pointLight.position.set(0, 0, 5);
        lightRef.current = pointLight;
        scene.add(pointLight);

        let frameId;
        const animate = (t) => {
            material.uniforms.time.value = t * 0.0003;
            mesh.rotation.y += 0.0005;
            mesh.rotation.x += 0.0002;
            renderer.render(scene, camera);
            frameId = requestAnimationFrame(animate);
        };

        animate(0);

        const handleResize = () => {
            camera.aspect = currentMount.clientWidth / currentMount.clientHeight;
            camera.updateProjectionMatrix();
            renderer.setSize(currentMount.clientWidth, currentMount.clientHeight);
        };

        const handleMouseMove = (event) => {
            const x = (event.clientX / window.innerWidth) * 2 - 1;
            const y = -(event.clientY / window.innerHeight) * 2 + 1;
            const vec = new THREE.Vector3(x, y, 0.5).unproject(camera);
            const dir = vec.sub(camera.position).normalize();
            const dist = -camera.position.z / dir.z;
            const pos = camera.position.clone().add(dir.multiplyScalar(dist));
            lightRef.current.position.copy(pos);
            material.uniforms.pointLightPos.value = pos;
        };

        // Keep the blob color locked to the live theme/palette. The token
        // resolves differently per data-theme + data-palette, so re-read it
        // whenever those attributes flip.
        const syncThemeColor = () => {
            material.uniforms.color.value = readCssColor('--primary', '#3fbedf');
        };
        const themeObserver = new MutationObserver(syncThemeColor);
        themeObserver.observe(document.documentElement, {
            attributes: true,
            attributeFilter: ['data-theme', 'data-palette'],
        });

        window.addEventListener('resize', handleResize);
        window.addEventListener('mousemove', handleMouseMove);

        return () => {
            cancelAnimationFrame(frameId);
            themeObserver.disconnect();
            window.removeEventListener('resize', handleResize);
            window.removeEventListener('mousemove', handleMouseMove);
            currentMount.removeChild(renderer.domElement);
            geometry.dispose();
            material.dispose();
            renderer.dispose();
        };
    }, []);

    return <div ref={mountRef} className="absolute inset-0 z-0 h-full w-full" />;
}

export function AnomalousMatterHero({
    title = 'Observation Log: Anomaly 7',
    subtitle = 'Matter in a state of constant, beautiful flux.',
    description = 'A new form of digital existence has been observed. It responds to stimuli, changes form, and exudes an unknown energy. Further study is required.',
    primaryAction,
    secondaryAction,
}) {
    return (
        <section role="banner" className="relative min-h-[100dvh] w-full overflow-hidden bg-[hsl(var(--background))] text-[hsl(var(--foreground))]">
            <Suspense fallback={<div className="h-full w-full bg-[hsl(var(--background))]" />}>
                <GenerativeArtScene />
            </Suspense>

            <div
                aria-hidden
                className="pointer-events-none absolute inset-0 z-[5]"
                style={{
                    background:
                        'radial-gradient(circle at 50% 35%, hsl(var(--primary) / 0.12), transparent 55%)',
                }}
            />
            <div className="absolute inset-0 z-10 bg-gradient-to-t from-[hsl(var(--background))] via-[hsl(var(--background)/0.78)] to-transparent" />

            <div className="relative z-20 flex min-h-[100dvh] flex-col items-center justify-end pb-20 text-center md:pb-28">
                <div className="max-w-4xl px-4 animate-[fadeIn_0.7s_ease-out]">
                    <h1 className="font-mono text-xs uppercase tracking-[0.45em] text-[hsl(var(--primary)/0.8)]">{title}</h1>
                    <p className="mt-4 text-4xl font-semibold leading-tight tracking-tight text-[hsl(var(--foreground))] md:text-6xl">{subtitle}</p>
                    <p className="mx-auto mt-6 max-w-2xl text-base leading-relaxed text-[hsl(var(--muted-foreground))] md:text-lg">{description}</p>

                    {(primaryAction || secondaryAction) && (
                        <div className="mt-10 flex flex-wrap items-center justify-center gap-3">
                            {primaryAction && (
                                <Button
                                    onClick={primaryAction.onClick}
                                    variant="default"
                                    size="lg"
                                    className="shadow-[0_0_0_1px_rgba(255,255,255,0.08),0_22px_70px_rgba(0,0,0,0.65)]"
                                    data-dashboard-hover
                                >
                                    {primaryAction.label}
                                </Button>
                            )}
                            {secondaryAction && (
                                <Button onClick={secondaryAction.onClick} variant="outline" size="lg" data-dashboard-hover>
                                    {secondaryAction.label}
                                </Button>
                            )}
                        </div>
                    )}
                </div>
            </div>
        </section>
    );
}
