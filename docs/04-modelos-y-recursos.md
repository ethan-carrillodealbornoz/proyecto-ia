# Modelos y gestión de recursos

## 1. Objetivo

Documentar la integración de motores de inferencia, modelos locales y recursos de hardware.

## 2. Componentes

La arquitectura del proyecto contempla integración con llama.cpp y aceleración Vulkan. La disponibilidad efectiva depende de la compilación, backend, drivers y parámetros utilizados.

Documentar para cada motor:
- Ruta del ejecutable.
- Versión y commit/build.
- Backend activo.
- Parámetros de inicio.
- Host y puerto.
- Modelo cargado.
- Contexto configurado y contexto efectivo.
- Capas descargadas a GPU.
- Tipo y tamaño de caché KV.
- Buffers adicionales.
- Estado de readiness.

## 3. Inventario de modelos

Mantener una tabla actualizada, sin publicar rutas personales:

| Rol | Modelo | Cuantización | Contexto | Backend | Estado |
|---|---|---|---|---|---|
| Orquestador | Configuración local | Por verificar | Por verificar | Por verificar | Por verificar |
| Worker | Configuración local | Por verificar | Por verificar | Por verificar | Por verificar |

No incluir rutas absolutas del equipo ni asumir que un modelo está disponible en todas las instalaciones.

## 4. Presupuesto de recursos

Considerar:
- Pesos del modelo.
- Caché KV por contexto y concurrencia.
- Buffers del backend.
- Memoria de tablas auxiliares.
- VRAM reservada por escritorio y drivers.
- RAM del sistema.
- Otros modelos residentes.
- Picos durante carga y descarga.

La suma de tamaños de archivo no equivale al consumo total de memoria en ejecución.

## 5. Política de carga

Recomendaciones:
1. Comprobar memoria disponible antes de iniciar.
2. Evitar cargar modelos no necesarios.
3. Mantener un único responsable del ciclo de vida.
4. Esperar readiness antes de enviar inferencias.
5. Detectar procesos que no arrancan o no terminan.
6. Liberar recursos al detener el servicio.
7. No cambiar parámetros de producción sin medir el impacto.

## 6. Diagnóstico

Ante falta de memoria:
- Registrar RAM y VRAM libres antes y después.
- Comprobar modelos residentes.
- Revisar contexto efectivo y concurrencia.
- Revisar offload y buffers.
- Consultar logs del motor.
- Reducir una variable cada vez y comparar.

No reducir contexto ni cambiar cuantización automáticamente sin conocer el impacto funcional.

## 7. Métricas recomendadas

- Tiempo de carga.
- Tiempo hasta readiness.
- RAM/VRAM antes, durante y después.
- Tokens por segundo.
- Latencia de primera respuesta.
- Contexto efectivo.
- Errores de asignación de memoria.
- Tiempo de parada y memoria liberada.

Los valores medidos deben acompañarse de versión de motor, modelo, cuantización y configuración.
