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
import { useCallback, useState } from 'react';
import { t } from '@apache-superset/core/translation';
import { getClientErrorObject, SupersetClient } from '@superset-ui/core';
import type { AiChatResponse, AiMessage } from '../types';
import type { AiSqlLabContext } from './useSqlLabContext';

type ValidateSqlResponse = {
  valid: boolean;
  reason?: string | null;
};

const SQL_BLOCK_REGEX = /```sql\s*([\s\S]*?)```/i;

const createMessageId = () =>
  `${Date.now().toString(36)}-${Math.random().toString(36).slice(2)}`;

const isAiChatResponse = (value: unknown): value is AiChatResponse =>
  typeof value === 'object' &&
  value !== null &&
  'answer' in value &&
  typeof (value as AiChatResponse).answer === 'string';

const isValidateSqlResponse = (value: unknown): value is ValidateSqlResponse =>
  typeof value === 'object' &&
  value !== null &&
  'valid' in value &&
  typeof (value as ValidateSqlResponse).valid === 'boolean';

const extractSqlBlock = (content: string) =>
  SQL_BLOCK_REGEX.exec(content)?.[1]?.trim();

export default function useAiChat(context: AiSqlLabContext) {
  const [messages, setMessages] = useState<AiMessage[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [validationMessage, setValidationMessage] = useState<string | null>(
    null,
  );

  const sendMessage = useCallback(
    async (question: string) => {
      if (!context.databaseId) {
        setError(t('Select a database before asking Upesi AI.'));
        return;
      }

      const userMessage: AiMessage = {
        id: createMessageId(),
        role: 'user',
        content: question,
      };
      setMessages(currentMessages => [...currentMessages, userMessage]);
      setLoading(true);
      setError(null);
      setValidationMessage(null);

      try {
        const { json } = await SupersetClient.post({
          endpoint: '/api/v1/ai/chat',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            database_id: context.databaseId,
            schema: context.schema,
            question,
            history: messages.map(({ role, content }) => ({ role, content })),
          }),
        });
        const { result } = json as { result: unknown };
        if (!isAiChatResponse(result)) {
          throw new Error(t('Upesi AI returned an unexpected response.'));
        }

        const sql = result.sql || extractSqlBlock(result.answer);
        const assistantMessage: AiMessage = {
          id: createMessageId(),
          role: 'assistant',
          content: result.answer,
          sql: sql ?? undefined,
          warnings: result.warnings,
        };
        setMessages(currentMessages => [...currentMessages, assistantMessage]);
      } catch (response) {
        const clientError = await getClientErrorObject(response);
        setError(clientError.message || t('Upesi AI request failed.'));
      } finally {
        setLoading(false);
      }
    },
    [context.databaseId, context.schema, messages],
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
    error,
    loading,
    messages,
    sendMessage,
    validateSql,
    validationMessage,
  };
}
