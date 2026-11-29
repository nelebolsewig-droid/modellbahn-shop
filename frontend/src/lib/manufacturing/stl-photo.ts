/*
 * A part's photo from its STL, rendered in the browser (no load on the server): grey
 * resin as it comes off the printer, three-quarter view from above, soft studio light,
 * transparent background. The shop shows these photos as a kit's contents.
 */

/** For the file picker. */
export const STL_ACCEPT = ".stl,model/stl,application/sla";

/** Edge of the square photo in pixels: large enough for the shop's sizes. */
const SIZE = 1600;

/** Grey resin, a touch warm, like a print washed and cured. */
const RESIN = 0x8e9093;

/** An STL file rendered to a PNG named after the part. */
export async function stlPhoto(stl: File, name: string): Promise<File> {
  const three = await import("three");
  const { STLLoader } = await import("three/addons/loaders/STLLoader.js");
  const geometry = new STLLoader().parse(await stl.arrayBuffer());
  if (!geometry.getAttribute("position") || geometry.getAttribute("position").count === 0) {
    throw new Error("empty STL");
  }
  // Slicers and CAD save Z up; three.js stands Y up.
  geometry.rotateX(-Math.PI / 2);
  geometry.computeVertexNormals();
  geometry.computeBoundingBox();
  const box = geometry.boundingBox ?? new three.Box3();
  const centre = box.getCenter(new three.Vector3());
  geometry.translate(-centre.x, -box.min.y, -centre.z);
  geometry.computeBoundingSphere();
  const radius = geometry.boundingSphere?.radius ?? 1;
  const height = box.max.y - box.min.y;

  const scene = new three.Scene();
  const material = new three.MeshStandardMaterial({ color: RESIN, roughness: 0.55, metalness: 0.05 });
  const mesh = new three.Mesh(geometry, material);
  scene.add(mesh);

  scene.add(new three.HemisphereLight(0xffffff, 0x2a2a2a, 0.8));
  const key = new three.DirectionalLight(0xffffff, 3);
  key.position.set(radius * 2, radius * 3, radius * 2.5);
  scene.add(key);
  const fill = new three.DirectionalLight(0xfff4e8, 0.7);
  fill.position.set(-radius * 3, radius, radius);
  scene.add(fill);
  const rim = new three.DirectionalLight(0xffffff, 1.2);
  rim.position.set(-radius, radius * 2, -radius * 3);
  scene.add(rim);

  // Three-quarter view from above; the whole part fits with a narrow margin.
  const fov = 30;
  const camera = new three.PerspectiveCamera(fov, 1, radius / 100, radius * 100);
  const distance = (radius / Math.sin(three.MathUtils.degToRad(fov) / 2)) * 1.02;
  const target = new three.Vector3(0, height / 2, 0);
  const direction = new three.Vector3(1, 0.75, 1.25).normalize();
  camera.position.copy(target).addScaledVector(direction, distance);
  camera.lookAt(target);

  const canvas = document.createElement("canvas");
  const renderer = new three.WebGLRenderer({ canvas, antialias: true, alpha: true, preserveDrawingBuffer: true });
  try {
    renderer.setPixelRatio(1);
    renderer.setSize(SIZE, SIZE, false);
    renderer.setClearColor(0x000000, 0);
    renderer.outputColorSpace = three.SRGBColorSpace;
    renderer.toneMapping = three.ACESFilmicToneMapping;
    renderer.render(scene, camera);
    const blob = await new Promise<Blob | null>((resolve) => canvas.toBlob(resolve, "image/png"));
    if (blob === null) {
      throw new Error("no image");
    }
    return new File([blob], `${fileName(name)}.png`, { type: "image/png" });
  } finally {
    renderer.dispose();
    geometry.dispose();
    material.dispose();
  }
}

/** "Drehgestell vorn H0" → "drehgestell-vorn-h0". */
export function fileName(name: string): string {
  const slug = name
    .toLowerCase()
    .normalize("NFKD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/ß/g, "ss")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-|-$/g, "");
  return slug || "teil";
}
