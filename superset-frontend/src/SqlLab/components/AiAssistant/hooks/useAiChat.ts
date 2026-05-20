/**
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements.  See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership.  The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License.  You may obtain a copy of the License at
 *
 *   http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied.  See the License for the
 * specific language governing permissions and limitations
 * under the License.
 */
import { useCallback, useMemo, useState } from 'react';
import { t } from '@apache-superset/core/translation';
import { getClientErrorObject, SupersetClient } from '@superset-ui/core';
import {
  OpenAIChatProvider,
  XRequest,
  useAiXChat,
  type XModelMessage,
  type XModelParams,
  type XModelResponse,
  type XRequestOptions,
} from 'src/components/Ai';
import type { AiMessage, AiMessageRole } from '../types';
import type { AiSqlLabContext } from './useSqlLabContext';

type AiChatRequest = XModelParams & {
  database_id: number;
  schema?: string;
};

type ValidateSqlResponse = {
  valid: boolean;
  reason?: string | null;
};

const SQL_BLOCK_REGEX = /```sql\s*([\s\S]*?)```/i;

const isValidateSqlResponse = (value: unknown): value is ValidateSqlResponse =>
  typeof value === 'object' &&
  value !== null &&
  'valid' in value &&
  typeof (value as ValidateSqlResponse).valid === 'boolean';

const extractSqlBlock = (content: string) =>
  SQL_BLOCK_REGEX.exec(content)?.[1]?.trim();

const contentToString = (content: XModelMessage['content']) =>
  typeof content === 'string' ? content : content.text;

const toAiRole = (role: string): AiMessageRole =>
  role === 'user' ? 'user' : 'assistant';

const supersetFetch = async (
  baseURL: Parameters<typeof fetch>[0],
  options: XRequestOptions<AiChatRequest, XModelResponse>,
) => {
  const headers = new Headers(options.headers);
  const csrfToken = await SupersetClient.getCSRFToken();
  if (csrfToken) {
    headers.set('X-CSRFToken', csrfToken);
  }
  return fetch(baseURL, {
    ...options,
    credentials: 'same-origin',
    headers,
  });
};

export default function useAiChat(context: AiSqlLabContext) {
  const [error, setError] = useState<string | null>(null);
  const [validationMessage, setValidationMessage] = useState<string | null>(
    null,
  );

  const provider = useMemo(
    () =>
      new OpenAIChatProvider<XModelMessage, AiChatRequest, XModelResponse>({
        request: XRequest<AiChatRequest, XModelResponse, XModelMessage>(
          '/api/v1/ai/chat/completions',
          {
            fetch: supersetFetch,
            headers: { 'Content-Type': 'application/json' },
            manual: true,
          },
        ),
      }),
    [],
  );

  const {
    abort,
    isRequesting,
    messages: chatMessages,
    onReload,
    onRequest,
  } = useAiXChat<XModelMessage, XModelMessage, AiChatRequest, XModelResponse>({
    provider,
    requestPlaceholder: () => ({
      role: 'assistant',
      content: t('Please wait...'),
    }),
    requestFallback: (_requestParams, { error: requestError }) => ({
      role: 'assistant',
      content: requestError.message || t('Upesi AI request failed.'),
    }),
  });

  const messages = useMemo<AiMessage[]>(
    () =>
      chatMessages.map(({ id, message, status }) => {
        const role = toAiRole(message.role);
        const content = contentToString(message.content);
        return {
          id: String(id),
          role,
          content,
          status,
          sql: role === 'assistant' ? extractSqlBlock(content) : undefined,
          warnings:
            status === 'error' ? [t('Upesi AI request failed.')] : undefined,
        };
      }),
    [chatMessages],
  );

  const sendMessage = useCallback(
    (question: string) => {
      if (!context.databaseId) {
        setError(t('Select a database before asking Upesi AI.'));
        return;
      }

      setError(null);
      setValidationMessage(null);
      onRequest({
        database_id: context.databaseId,
        schema: context.schema,
        messages: [{ role: 'user', content: question }],
      });
    },
    [context.databaseId, context.schema, onRequest],
  );

  const retryMessage = useCallback(
    (messageId: string) => {
      if (!context.databaseId) {
        setError(t('Select a database before asking Upesi AI.'));
        return;
      }
      onReload(messageId, {
        database_id: context.databaseId,
        schema: context.schema,
      });
    },
    [context.databaseId, context.schema, onReload],
  );

  const validateSql = useCallback(async (sql: string) => {
    setValidationMessage(null);
    try {
      const { json } = await SupersetClient.post({
        endpoint: '/api/v1/ai/validate-sql',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sql }),
      });
      const { result } = json as { result: unknown };
      if (!isValidateSqlResponse(result)) {
        throw new Error(t('SQL validation returned an unexpected response.'));
      }
      setValidationMessage(
        result.valid
          ? t('SQL is read-only.')
          : result.reason || t('SQL is unsafe.'),
      );
    } catch (response) {
      const clientError = await getClientErrorObject(response);
      setValidationMessage(clientError.message || t('SQL validation failed.'));
    }
  }, []);

  return {
    abort,
    error,
    loading: isRequesting,
    messages,
    retryMessage,
    sendMessage,
    validateSql,
    validationMessage,
  };
}
