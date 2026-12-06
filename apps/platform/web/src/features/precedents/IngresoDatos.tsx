// "Nuevo ingreso"'s first section (HIF-246): the project's data, each field with its review, and
// beside them the map of where the project is (IngresoMap). Kept out of IngresoForm.tsx, which owns
// the state and the review queue.
import { Heading, Select, TextInput } from "@hif/web/ui";
import type { ReactNode } from "react";

import { DATOS_KEYS, type Datos, type DatosKey } from "./fieldReviewLogic";
import { DATOS_LABEL, INSTRUMENTS } from "./ingresoDraft";
import { IngresoMap } from "./IngresoMap";
import type { PrecedentsFixture } from "./types";

interface IngresoDatosProps {
  fixture: PrecedentsFixture;
  datos: Datos;
  /** The titular asked the agent to review (the map's search for comparables starts). */
  searched: boolean;
  map: boolean;
  fieldId: (key: DatosKey) => string;
  onChange: (key: DatosKey, value: string) => void;
  /** A choice (the instrument) is reviewed at once; a typed field on blur. */
  onPick: (key: DatosKey, value: string) => void;
  onBlur: (key: DatosKey) => void;
  review: (key: DatosKey) => ReactNode;
}

export function IngresoDatos(props: IngresoDatosProps) {
  const { fixture, datos, fieldId, onChange, onPick, onBlur, review } = props;
  return (
    <section className="hif-ingreso__section" aria-labelledby="hif-ingreso-datos">
      <Heading level={2} size="md" id="hif-ingreso-datos">
        Datos del proyecto
      </Heading>
      <div className="hif-ingreso__datos-layout">
        <div className="hif-ingreso__datos">
          {DATOS_KEYS.map((key) => (
            <div key={key} id={fieldId(key)} className="hif-ingreso__field">
              {key === "instrumento" ? (
                <Select
                  label={DATOS_LABEL[key]}
                  options={INSTRUMENTS}
                  value={datos[key]}
                  onChange={(e) => {
                    onPick(key, e.target.value);
                  }}
                />
              ) : (
                <TextInput
                  label={DATOS_LABEL[key]}
                  hint={
                    key === "tipologia" ? "Letra, punto y número; por ejemplo, ñ.3." : undefined
                  }
                  value={datos[key]}
                  onChange={(e) => {
                    onChange(key, e.target.value);
                  }}
                  onBlur={() => {
                    onBlur(key);
                  }}
                />
              )}
              {review(key)}
            </div>
          ))}
        </div>
        <IngresoMap
          fixture={fixture}
          comuna={datos.comuna}
          searched={props.searched}
          map={props.map}
        />
      </div>
    </section>
  );
}
