/** Adaptador do modelo próprio. Não usa provedor externo como substituto. */
export class ModelNotConfiguredError extends Error {
 constructor(){super("O modelo próprio HARUNEXA ainda não foi conectado.");this.name="ModelNotConfiguredError";}
}
export function getEngineStatus(){return Object.freeze({ready:false,provider:"own-model",reason:"model-artifact-not-configured"});}
export async function generateReply(_messages){throw new ModelNotConfiguredError();}